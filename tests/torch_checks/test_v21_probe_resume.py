"""Compare240-source v21 checkpoint resume to an independent CPU optimizer."""

import contextlib
import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
from v20_train_core import cosine_lr
from v2010_stable import source_order, train_segment


class ProbeResumeTest(unittest.TestCase):
    def test_segment_resume_preserves_weights_moments_and_every_source(self):
        class Model(torch.nn.Linear):
            def save_pretrained(self, path, **kwargs):
                path.mkdir()
                torch.save(self.state_dict(), path / "weights.pt")

        count, accumulation = 241, 4
        config = {
            "authorization": "USER-APPROVED v21",
            "epochs": 1,
            "gradient_accumulation": accumulation,
            "learning_rate": 2.5e-5,
        }
        rows = [{"id": str(i), "target": i % 2} for i in range(count)]
        schedule = {"schedule_total_updates": math.ceil(count / accumulation)}
        torch.manual_seed(2026)
        model = Model(2, 2)
        reference = copy.deepcopy(model)
        optimizer = torch.optim.AdamW(model.parameters(), lr=2.5e-5, weight_decay=0)
        control = torch.optim.AdamW(reference.parameters(), lr=2.5e-5, weight_decay=0)
        x = torch.tensor([[0.1, -0.2]])
        logits = lambda m, row: (m(x), torch.tensor([row["target"]]))
        order = source_order(count, 0)
        for update, start in enumerate(range(0, count, accumulation)):
            selected = order[start : start + accumulation]
            control.zero_grad(set_to_none=True)
            control.param_groups[0]["lr"] = cosine_lr(
                update,
                schedule["schedule_total_updates"],
                peak=2.5e-5,
                warmup_ratio=0.05,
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
                    config,
                    rows,
                    schedule,
                    first,
                    600,
                    None,
                )
                checkpoint = json.loads((first / "training.json").read_text())
                self.assertEqual(checkpoint["segment_sources"], 240)
                self.assertIsNotNone(checkpoint["guard"]["first_checkpoint_loss"])
                restarted = Model(2, 2)
                restarted.load_state_dict(
                    torch.load(first / "adapter/weights.pt", weights_only=True)
                )
                resumed_optimizer = torch.optim.AdamW(
                    restarted.parameters(), lr=9, weight_decay=0
                )
                result = train_segment(
                    restarted,
                    resumed_optimizer,
                    torch.amp.GradScaler("cpu", enabled=False),
                    dict(restarted.named_parameters()),
                    config,
                    rows,
                    schedule,
                    second,
                    600,
                    first,
                )
            self.assertTrue(result["complete"])
            self.assertEqual(result["next_position"], {"epoch": 1, "cursor": 0})
            self.assertEqual(
                result["guard"]["first_checkpoint_loss"],
                checkpoint["guard"]["first_checkpoint_loss"],
            )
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
                            resumed_optimizer.state_dict()["state"][key][name], expected
                        )
                    )


if __name__ == "__main__":
    unittest.main()
