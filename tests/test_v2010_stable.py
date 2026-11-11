import contextlib
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v18_function_mask import augment
from v20_train_core import cosine_lr
from v2010_prepare import unmask
from v2010_score import boundary
from v2010_stable import (
    GUARD,
    fingerprint,
    groups,
    guard_verdict,
    recipe,
    source_order,
    update_loss_guard,
)


class StableTests(unittest.TestCase):
    def config(self, count=817):
        return {
            "authorization": "USER-APPROVED v20.10",
            "variant": "G1",
            "fit_arm": "S1",
            "epochs": 2,
            "rank": 64,
            "supervision": "all",
            "parallelism": "single",
            "compact_json": False,
            "lora_input_autocast": True,
            "grad_clip": 1.0,
            "warmup_ratio": 0.05,
            "collapse_guard": GUARD,
            "attempt_cap_seconds": 43200,
            "hard_wall_seconds": 12600,
            "learning_rate": 1e-4,
            "gradient_accumulation": 16,
            "model": {"base_model": "Qwen/Qwen3-4B-Instruct-2507"},
            "source_ids": [str(i) for i in range(count)],
            "excluded_ancestry": ["heldout"],
            "messages_sha256": "test",
            "controller": {"timeout": 30},
        }

    def test_exact_coverage_and_short_batch(self):
        first = groups(817, 0, 16)
        second = groups(817, 800, 16)
        self.assertEqual([i for g in first + second for i in g], list(range(817)))
        self.assertEqual([len(g) for g in second], [16, 1])
        with self.assertRaises(ValueError):
            groups(817, 799, 16)

    def test_fixed_guard_thresholds_and_persistent_minimum(self):
        state = {}
        self.assertFalse(update_loss_guard(state, [1.0] * 200))
        self.assertFalse(update_loss_guard(state, [1.25] * 200))
        self.assertTrue(update_loss_guard(state, [1.251] * 200))
        self.assertEqual(state["loss_running_minimum"], 1.0)
        q = {"complete": True, "samples": 20, "score": 30, "timeouts": 4}
        self.assertEqual(guard_verdict(q, {}), "CONTINUE")
        self.assertEqual(guard_verdict({**q, "timeouts": 5}, {}), "STOP")
        self.assertEqual(guard_verdict({**q, "score": 29.99}, {}), "STOP")
        self.assertEqual(guard_verdict(q, state), "STOP")
        self.assertEqual(guard_verdict({**q, "complete": False}, {}), "INCOMPLETE_STOP")
        self.assertTrue(update_loss_guard({}, [float("nan")]))

    def test_recipe_keeps_heldouts_and_uses_optimizer_update_schedule(self):
        cfg = self.config()
        rows = [{"id": sid} for sid in cfg["source_ids"]]
        self.assertEqual(recipe(cfg, rows)["schedule_total_updates"], 104)
        with self.assertRaisesRegex(ValueError, "ancestry"):
            recipe(cfg, [{**rows[0], "parent_id": "heldout"}] + rows[1:])
        for key, value in [
            ("warmup_ratio", 0.03),
            ("gradient_accumulation", 1),
            ("learning_rate", 2e-4),
            ("epochs", 3),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                recipe({**cfg, key: value}, rows)
        s2 = {
            **cfg,
            "fit_arm": "S2",
            "learning_rate": 5e-5,
            "gradient_accumulation": 1,
            "i13_verdict": "FAIL",
        }
        with self.assertRaisesRegex(ValueError, "I13"):
            recipe(s2, rows)

    def test_unmask_restores_schema_values_observations_and_ask(self):
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "notes.add",
                    "description": "Use notes.add with title",
                    "parameters": {
                        "type": "object",
                        "properties": {"title": {"type": "string"}},
                        "required": ["title"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "sys.ask_missing_info",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "tool_name": {"type": "string"},
                            "params": {"type": "array"},
                        },
                        "required": ["tool_name", "params"],
                    },
                },
            },
        ]
        messages = [
            {"role": "user", "content": "Use notes.add"},
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "function": {
                            "name": "notes.add",
                            "arguments": {"title": "keep me"},
                        }
                    }
                ],
            },
            {"role": "tool", "name": "notes.add", "content": "unaltered"},
        ]
        target = {
            "role": "assistant",
            "tool_calls": [
                {
                    "function": {
                        "name": "sys.ask_missing_info",
                        "arguments": {"tool_name": "notes.add", "params": ["title"]},
                    }
                }
            ],
        }
        masked = augment(messages, target, tools, seed="fixture", mask_ratio=1)
        row = {
            "id": "x",
            "messages": masked["messages"] + [masked["target"]],
            "tools": masked["tools"],
            "function_masked": True,
            "mask_mapping": masked["mapping"],
        }
        restored = unmask(row)
        self.assertEqual(restored["messages"], messages + [target])
        self.assertEqual(restored["tools"], tools)
        self.assertTrue(row["function_masked"])

    def test_accumulated_resume_matches_uninterrupted_adam(self):
        try:
            import torch
        except ImportError:
            self.skipTest("Optional CPU torch/PEFT unavailable")
        from v2010_stable import train_segment

        class Model(torch.nn.Linear):
            def save_pretrained(self, path, **kwargs):
                path.mkdir()
                torch.save(self.state_dict(), path / "weights.pt")

        cfg = self.config()
        rows = [{"id": sid, "target": int(sid) % 2} for sid in cfg["source_ids"]]
        schedule = recipe(cfg, rows)
        torch.manual_seed(2026)
        model = Model(2, 2)
        reference = copy.deepcopy(model)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-4, weight_decay=0)
        control = torch.optim.AdamW(reference.parameters(), lr=1e-4, weight_decay=0)
        # Zero-variance input keeps the fixed loss-rise guard inactive.
        x = torch.tensor([[0.1, -0.2]])
        logits = lambda m, row: (m(x), torch.tensor([row["target"]]))
        order = source_order(len(rows), 0)
        for update, start in enumerate(range(0, len(rows), 16)):
            selected = order[start : start + 16]
            control.zero_grad(set_to_none=True)
            control.param_groups[0]["lr"] = cosine_lr(
                update, schedule["schedule_total_updates"], peak=1e-4, warmup_ratio=0.05
            )
            for index in selected:
                values, labels = logits(reference, rows[index])
                (
                    torch.nn.functional.cross_entropy(values, labels) / len(selected)
                ).backward()
            torch.nn.utils.clip_grad_norm_(reference.parameters(), 1.0)
            control.step()
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / "first", Path(directory) / "second"
            first.mkdir()
            second.mkdir()
            with (
                patch("v20_g0_cuda.assistant_logits", logits),
                patch(
                    "peft.helpers.disable_input_dtype_casting",
                    lambda *a, **k: contextlib.nullcontext(),
                ),
                patch("torch.autocast", lambda *a, **k: contextlib.nullcontext()),
                patch("torch.cuda.get_rng_state_all", return_value=[]),
                patch("torch.cuda.set_rng_state_all"),
            ):
                train_segment(
                    model,
                    optimizer,
                    torch.amp.GradScaler("cpu", enabled=False),
                    dict(model.named_parameters()),
                    cfg,
                    rows,
                    schedule,
                    first,
                    600,
                    None,
                )
                restarted = Model(2, 2)
                restarted.load_state_dict(
                    torch.load(first / "adapter/weights.pt", weights_only=True)
                )
                fresh_optimizer = torch.optim.AdamW(
                    restarted.parameters(), lr=9, weight_decay=0
                )
                result = train_segment(
                    restarted,
                    fresh_optimizer,
                    torch.amp.GradScaler("cpu", enabled=False),
                    dict(restarted.named_parameters()),
                    cfg,
                    rows,
                    schedule,
                    second,
                    600,
                    first,
                )
            self.assertTrue(result["complete"])
            self.assertEqual(result["updates"], 52)
            self.assertEqual(result["next_position"], {"epoch": 1, "cursor": 0})
            seen = [
                json.loads(line)["source"]
                for p in (first, second)
                for line in (p / "steps.jsonl").read_text().splitlines()
            ]
            self.assertEqual(seen, [rows[i]["id"] for i in order])
            for actual, expected in zip(
                restarted.parameters(), reference.parameters(), strict=True
            ):
                self.assertTrue(torch.equal(actual, expected))
            for key, state in control.state_dict()["state"].items():
                for name, expected in state.items():
                    self.assertTrue(
                        torch.equal(
                            fresh_optimizer.state_dict()["state"][key][name], expected
                        )
                    )

    def test_boundary_rejects_replay_and_charges_prior_segments(self):
        cfg = self.config()
        plan = {"job": "fixture", "hard_wall_seconds": 12600}
        training = {
            "source_config": cfg,
            "epoch": 1,
            "complete": False,
            "segment_sources": 800,
            "next_position": {"epoch": 0, "cursor": 800},
            "guard": {
                "fingerprint": fingerprint(cfg),
                "epoch": 0,
                "cursor": 800,
                "sources_seen": 800,
                "loss_guard_stop": False,
            },
        }
        order = source_order(817, 0)
        steps = [
            {"source": str(order[p]), "position": p, "epoch": 1} for p in range(800)
        ]
        quality = {"complete": True, "expected": 20, "score": 30, "timeouts": 4}
        collection = {"job": "fixture", "gpu_hours_actual": 1}
        wall = {"elapsed_seconds": 3500, "hard_budget_seconds": 12600}
        result = boundary(plan, cfg, training, steps, quality, collection, wall)
        self.assertTrue(result["continuation_eligible"])
        self.assertEqual(result["remaining_seconds"], 39600)
        with self.assertRaisesRegex(ValueError, "reordered"):
            boundary(plan, cfg, training, steps[::-1], quality, collection, wall)
        result = boundary(
            plan,
            cfg,
            training,
            steps,
            quality,
            collection,
            {**wall, "elapsed_seconds": 12601},
        )
        self.assertEqual(result["guard_status"], "BUDGET_STOP")
        resumed = {
            **plan,
            "continuation": {
                "next_position": {"epoch": 0, "cursor": 800},
                "sources_seen": 800,
                "charged_seconds": 3600,
            },
        }
        training = copy.deepcopy(training)
        training.update(
            complete=True, segment_sources=17, next_position={"epoch": 1, "cursor": 0}
        )
        training["guard"].update(cursor=817, sources_seen=817)
        steps = [
            {"source": str(order[p]), "position": p, "epoch": 1}
            for p in range(800, 817)
        ]
        result = boundary(resumed, cfg, training, steps, quality, collection, wall)
        self.assertTrue(result["requires_epoch_gate"])
        self.assertFalse(result["continuation_eligible"])
        self.assertEqual(result["remaining_seconds"], 36000)
