"""Real CPU AdamW/scaler/RNG parity. No CUDA or pretrained model is loaded."""

import copy
import hashlib
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch
from torch.nn import functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import multi_epoch_cuda as core
from multi_epoch_plan import build_plan


class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(7, 4)
        self.embedding.weight.requires_grad_(False)
        self.dropout = torch.nn.Dropout(0.3)
        self.head = torch.nn.Linear(4, 7)

    def forward(self, input_ids, use_cache, logits_to_keep):
        value = self.dropout(self.embedding(input_ids))
        value = value * (1 + random.random() * 0.01)
        return SimpleNamespace(logits=self.head(value[:, -logits_to_keep:]))


class ForcedSkipScaler(torch.amp.GradScaler):
    """Inject inf gradients; the actual CPU GradScaler performs detection/skip."""

    def __init__(self):
        super().__init__("cpu", init_scale=8, growth_interval=2)
        self.attempt = 0

    def step(self, optimizer, *args, **kwargs):
        if self.attempt in {1, 3, 6}:
            optimizer.param_groups[0]["params"][0].grad.fill_(float("inf"))
        self.attempt += 1
        return super().step(optimizer, *args, **kwargs)

    def state_dict(self):
        return super().state_dict() | {"attempt": self.attempt}

    def load_state_dict(self, state):
        state = dict(state)
        self.attempt = state.pop("attempt")
        super().load_state_dict(state)


def fixture():
    torch.manual_seed(2026)
    random.seed(2026)
    return Tiny()


class MultiEpochCudaTests(unittest.TestCase):
    def setUp(self):
        self.threads = torch.get_num_threads()
        self.torch_rng = torch.get_rng_state()
        self.python_rng = random.getstate()
        torch.set_num_threads(1)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.examples = [([i, 1, 3, 2, (i + 1) % 7], 2 + i % 2) for i in range(5)]

    def tearDown(self):
        torch.set_num_threads(self.threads)
        torch.set_rng_state(self.torch_rng)
        random.setstate(self.python_rng)

    def plan(self, epochs=1, **changes):
        options = {
            "epochs": epochs,
            "accumulation": 2,
            "seed": 2026,
            "peak_lr": 0.01,
            "pins": {k: c * 64 for k, c in zip(("data", "code", "render"), "abc")},
        }
        return build_plan(
            [{"id": f"p{i}", "source_id": f"s{i // 2}"} for i in range(5)],
            **(options | changes),
        )

    def run_core(self, model, plan, name, **options):
        defaults = {
            "output": self.root / name,
            "checkpoint_attempts": list(range(plan.total_groups + 1)),
            "provenance": {"test": "synthetic CPU only"},
            "scaler": torch.amp.GradScaler("cpu", enabled=False),
        }
        return core.train_epochs(model, self.examples, plan, **(defaults | options))

    def state(self, name, step):
        return torch.load(
            self.root / name / f"attempt-{step:06d}" / "state.pt", weights_only=True
        )

    def equal(self, a, b):
        self.assertEqual(type(a), type(b))
        if isinstance(a, torch.Tensor):
            self.assertEqual(a.dtype, b.dtype)
            self.assertTrue(torch.equal(a, b))
        elif isinstance(a, dict):
            self.assertEqual(a.keys(), b.keys())
            for key in a:
                self.equal(a[key], b[key])
        elif isinstance(a, (list, tuple)):
            self.assertEqual(len(a), len(b))
            for x, y in zip(a, b, strict=True):
                self.equal(x, y)
        else:
            self.assertEqual(a, b)

    def test_independent_literal_one_epoch_reference_update_by_update(self):
        # Literal legacy arithmetic; neither planner nor core loss builds oracle.
        reference = fixture()
        reference.train()
        parameters = [p for p in reference.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(parameters, lr=0.01, weight_decay=0)
        scaler = torch.amp.GradScaler("cpu", enabled=False)
        order = list(range(5))
        random.Random(2026).shuffle(order)
        states, exposures = [], []
        total = math.ceil(5 / 2)
        for step, begin in enumerate(range(0, 5, 2)):
            end = min(begin + 2, 5)
            warmup = max(1, math.ceil(total * 0.05))
            lr = (
                0.01 * (step + 1) / warmup
                if step < warmup
                else 0.01
                * 0.5
                * (1 + math.cos(math.pi * (step - warmup) / max(1, total - warmup - 1)))
            )
            for group in optimizer.param_groups:
                group["lr"] = lr
            optimizer.zero_grad(set_to_none=True)
            for index in order[begin:end]:
                tokens, offset = self.examples[index]
                tokens = torch.tensor(tokens)
                count = tokens.numel() - offset
                output = reference(
                    input_ids=tokens[:-1].unsqueeze(0),
                    use_cache=False,
                    logits_to_keep=count,
                )
                loss = F.cross_entropy(
                    output.logits.float().reshape(-1, output.logits.shape[-1]),
                    tokens[offset:],
                )
                scaler.scale(loss / (end - begin)).backward()
            scaler.step(optimizer)
            scaler.update()
            exposures.append([f"p{i}" for i in order[begin:end]])
            states.append(
                copy.deepcopy(
                    {
                        "trainable": {
                            n: p.detach().clone()
                            for n, p in reference.named_parameters()
                            if p.requires_grad
                        },
                        "optimizer": optimizer.state_dict(),
                        "scaler": scaler.state_dict(),
                        "python_rng": random.getstate(),
                        "torch_rng": torch.get_rng_state(),
                        "cuda_rng": [],
                    }
                )
            )
        actual = fixture()
        result = self.run_core(actual, self.plan(), "reference")
        for step, state in enumerate(states, 1):
            self.equal(state, self.state("reference", step))
        self.equal(reference.state_dict(), actual.state_dict())
        self.assertEqual(exposures, [row["pair_ids"] for row in result["journal"]])

    def test_every_boundary_one_two_three_epochs_exact_resume_including_skips(self):
        for epochs in (1, 2, 3):
            for skips in (False, True):
                plan = self.plan(epochs)

                def scaler(skips=skips):
                    return (
                        ForcedSkipScaler()
                        if skips
                        else torch.amp.GradScaler(
                            "cpu", init_scale=8, growth_interval=2
                        )
                    )

                full_name = f"full-{epochs}-{skips}"
                full = fixture()
                frozen = full.embedding.weight.detach().clone()
                result = self.run_core(full, plan, full_name, scaler=scaler())
                expected_draws = (random.random(), torch.rand(5))
                expected_state = self.state(full_name, plan.total_groups)
                for boundary in range(plan.total_groups + 1):
                    with self.subTest(epochs=epochs, skips=skips, boundary=boundary):
                        name = f"split-{epochs}-{skips}-{boundary}"
                        self.run_core(
                            fixture(), plan, name, scaler=scaler(), stop_after=boundary
                        )
                        resumed = fixture()
                        random.seed(999)
                        torch.manual_seed(999)
                        final = self.run_core(
                            resumed,
                            plan,
                            name,
                            scaler=scaler(),
                            resume=self.root / name / f"attempt-{boundary:06d}",
                        )
                        self.equal(result, final)
                        self.equal(full.state_dict(), resumed.state_dict())
                        self.equal(expected_state, self.state(name, plan.total_groups))
                        self.equal(expected_draws, (random.random(), torch.rand(5)))
                        self.assertTrue(torch.equal(frozen, resumed.embedding.weight))
                        self.assertEqual(
                            (self.root / full_name / "journal.jsonl").read_bytes(),
                            (self.root / name / "journal.jsonl").read_bytes(),
                        )
                for epoch in range(epochs):
                    rows = [row for row in result["journal"] if row["epoch"] == epoch]
                    self.assertEqual([len(row["pair_ids"]) for row in rows], [2, 2, 1])
                    self.assertEqual(
                        sorted(p for row in rows for p in row["pair_ids"]),
                        [f"p{i}" for i in range(5)],
                    )
                self.assertEqual(
                    result["cursor"]["skipped_updates"],
                    len({1, 3, 6} & set(range(plan.total_groups))) if skips else 0,
                )

    def test_changed_plan_data_code_provenance_and_checkpoint_policy_fail_closed(self):
        plan = self.plan()
        self.run_core(fixture(), plan, "changed", stop_after=1)
        resume = self.root / "changed/attempt-000001"
        variants = [
            {"plan": self.plan(2)},
            {"plan": self.plan(peak_lr=0.02)},
            {"plan": self.plan(pins={k: "d" * 64 for k in ("data", "code", "render")})},
            {"provenance": {"other": "recipe"}},
            {"checkpoint_attempts": [1, 3]},
        ]
        for variant in variants:
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                self.run_core(
                    fixture(),
                    variant.get("plan", plan),
                    "changed",
                    resume=resume,
                    **{k: v for k, v in variant.items() if k != "plan"},
                )
        self.examples[0][0][0] = 6
        with self.assertRaises(ValueError):
            self.run_core(fixture(), plan, "changed", resume=resume)

    def test_equal_shaped_parameter_registration_reorder_rejected_before_restore(self):
        # ARCH independent counterexample: sorted tensor metadata and optimizer
        # integer IDs are identical although the names' moment mapping differs.
        class Toy(torch.nn.Module):
            def __init__(self, reverse=False):
                super().__init__()
                for name in ["b", "a"] if reverse else ["a", "b"]:
                    values = torch.arange(49, dtype=torch.float32).reshape(7, 7)
                    self.register_parameter(
                        name,
                        torch.nn.Parameter(values * (0.003 if name == "a" else -0.005)),
                    )
                self.dropout = torch.nn.Dropout(0.2)

            def forward(self, input_ids, use_cache, logits_to_keep):
                x = self.dropout(F.one_hot(input_ids, 7).float())
                logits = x @ self.a + torch.roll(x, 1, -1) @ self.b * 0.37
                return SimpleNamespace(logits=logits[:, -logits_to_keep:])

        plan = self.plan(3)
        self.run_core(Toy(), plan, "order", stop_after=1)
        reversed_model = Toy(True)
        self.assertEqual(repr(Toy()), repr(reversed_model))
        before = copy.deepcopy(reversed_model.state_dict())
        python_rng, torch_rng = random.getstate(), torch.get_rng_state()
        with self.assertRaisesRegex(ValueError, "identity"):
            self.run_core(
                reversed_model, plan, "order", resume=self.root / "order/attempt-000001"
            )
        self.equal(before, reversed_model.state_dict())
        self.equal(python_rng, random.getstate())
        self.equal(torch_rng, torch.get_rng_state())

    def test_state_corruption_and_missing_optimizer_scaler_rng_rejected_before_mutation(
        self,
    ):
        plan = self.plan()
        self.run_core(
            fixture(), plan, "corrupt", stop_after=1, scaler=ForcedSkipScaler()
        )
        checkpoint = self.root / "corrupt/attempt-000001"
        original = (checkpoint / "state.pt").read_bytes()
        meta = json.loads((checkpoint / "checkpoint.json").read_text())
        for key in (
            "optimizer",
            "scaler",
            "python_rng",
            "torch_rng",
            "cuda_rng",
            "trainable",
        ):
            state = torch.load(checkpoint / "state.pt", weights_only=True)
            state.pop(key)
            torch.save(state, checkpoint / "state.pt")
            altered = meta | {
                "state_sha256": hashlib.sha256(
                    (checkpoint / "state.pt").read_bytes()
                ).hexdigest()
            }
            (checkpoint / "checkpoint.json").write_text(json.dumps(altered))
            model = fixture()
            before = copy.deepcopy(model.state_dict())
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_core(
                    model, plan, "corrupt", resume=checkpoint, scaler=ForcedSkipScaler()
                )
            self.equal(before, model.state_dict())
            (checkpoint / "state.pt").write_bytes(original)
        (checkpoint / "checkpoint.json").write_text(json.dumps(meta))
        (checkpoint / "state.pt").write_bytes(original[:-1] + b"X")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.run_core(
                fixture(), plan, "corrupt", resume=checkpoint, scaler=ForcedSkipScaler()
            )

    def test_stale_checkpoint_and_altered_journal_rejected(self):
        plan = self.plan()
        self.run_core(fixture(), plan, "stale", stop_after=2)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.run_core(
                fixture(), plan, "stale", resume=self.root / "stale/attempt-000001"
            )
        journal = self.root / "stale/journal.jsonl"
        rows = [json.loads(line) for line in journal.read_text().splitlines()]
        rows[0]["pair_ids"][0] = "changed"
        journal.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
        with self.assertRaisesRegex(ValueError, "altered"):
            self.run_core(
                fixture(), plan, "stale", resume=self.root / "stale/attempt-000002"
            )

    def test_immutable_checkpoint_and_interrupted_publication_recovery(self):
        plan = self.plan()
        expected = self.run_core(fixture(), plan, "expected")
        rename = core.os.rename

        def interrupted(source, target):
            if Path(target).name == "attempt-000001":
                raise OSError("simulated before publication")
            return rename(source, target)

        with (
            patch.object(core.os, "rename", side_effect=interrupted),
            self.assertRaises(OSError),
        ):
            self.run_core(fixture(), plan, "interrupted")
        self.assertFalse((self.root / "interrupted/attempt-000001").exists())
        self.assertFalse(list((self.root / "interrupted").glob(".attempt-*")))
        final = self.run_core(
            fixture(),
            plan,
            "interrupted",
            resume=self.root / "interrupted/attempt-000000",
        )
        self.equal(expected, final)
        before = (self.root / "interrupted/attempt-000000/state.pt").read_bytes()
        with self.assertRaises(FileExistsError):
            self.run_core(fixture(), plan, "interrupted")
        self.assertEqual(
            before, (self.root / "interrupted/attempt-000000/state.pt").read_bytes()
        )

    def test_crash_after_publish_before_journal_recovers_one_missing_record(self):
        plan = self.plan(2)
        expected = self.run_core(fixture(), plan, "expected")
        append = core._append

        def interrupted(path, row):
            if row["attempt"] == 3:
                raise OSError("simulated after publication")
            return append(path, row)

        with (
            patch.object(core, "_append", side_effect=interrupted),
            self.assertRaises(OSError),
        ):
            self.run_core(fixture(), plan, "interrupted")
        final = self.run_core(
            fixture(),
            plan,
            "interrupted",
            resume=self.root / "interrupted/attempt-000003",
        )
        self.equal(expected, final)
        self.equal(self.state("expected", 6), self.state("interrupted", 6))

    def test_legacy_and_missing_moment_checkpoints_rejected(self):
        plan = self.plan()
        self.run_core(fixture(), plan, "missing", stop_after=1)
        checkpoint = self.root / "missing/attempt-000001"
        state = self.state("missing", 1)
        state["optimizer"]["state"] = {}
        torch.save(state, checkpoint / "state.pt")
        meta = json.loads((checkpoint / "checkpoint.json").read_text())
        meta["state_sha256"] = hashlib.sha256(
            (checkpoint / "state.pt").read_bytes()
        ).hexdigest()
        (checkpoint / "checkpoint.json").write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError, "moments"):
            self.run_core(fixture(), plan, "missing", resume=checkpoint)
        (checkpoint / "checkpoint.json").write_text('{"step":307,"finished":true}')
        with self.assertRaisesRegex(ValueError, "metadata"):
            self.run_core(fixture(), plan, "missing", resume=checkpoint)

    def test_incomplete_optimizer_and_invalid_scaler_rejected(self):
        plan = self.plan()
        self.run_core(
            fixture(), plan, "bad-state", stop_after=1, scaler=ForcedSkipScaler()
        )
        checkpoint = self.root / "bad-state/attempt-000001"
        original = self.state("bad-state", 1)
        metadata = json.loads((checkpoint / "checkpoint.json").read_text())
        for variant in (
            "hyperparameter",
            "moment",
            "scaler-key",
            "scaler-value",
            "rng",
        ):
            state = copy.deepcopy(original)
            if variant == "hyperparameter":
                state["optimizer"]["param_groups"][0]["weight_decay"] = 0.5
            elif variant == "moment":
                state["optimizer"]["state"][0].pop("exp_avg")
            elif variant == "scaler-key":
                state["scaler"].pop("scale")
            elif variant == "scaler-value":
                state["scaler"]["scale"] = float("nan")
            else:
                state["torch_rng"] = torch.tensor([1, 2], dtype=torch.uint8)
            torch.save(state, checkpoint / "state.pt")
            metadata["state_sha256"] = hashlib.sha256(
                (checkpoint / "state.pt").read_bytes()
            ).hexdigest()
            (checkpoint / "checkpoint.json").write_text(json.dumps(metadata))
            model = fixture()
            before = copy.deepcopy(model.state_dict())
            with (
                self.subTest(variant=variant),
                self.assertRaises((ValueError, RuntimeError)),
            ):
                self.run_core(
                    model,
                    plan,
                    "bad-state",
                    resume=checkpoint,
                    scaler=ForcedSkipScaler(),
                )
            self.equal(before, model.state_dict())


if __name__ == "__main__":
    unittest.main()
