import copy
import unittest

from v15_train_core import (
    advance,
    epoch_order,
    schedule,
    validate_epoch_gate,
    validate_progress,
)


class V15ResumeTests(unittest.TestCase):
    def test_resume_visits_each_target_once_and_keeps_global_schedule(self):
        size, accumulation, epochs = 19, 8, 3
        progress = {"epoch": 0, "cursor": 0, "optimizer_updates": 0, "attempts": 0}
        seen, rates = [], []
        while progress["epoch"] < epochs:
            validate_progress(progress, size, accumulation, epochs)
            epoch, cursor = progress["epoch"], progress["cursor"]
            order = epoch_order(size, 2026, epoch)
            end = min(size, cursor + accumulation)
            if progress["attempts"] == 1:
                skipped = advance(progress, end, size, True)
                self.assertEqual(skipped["cursor"], cursor)
                self.assertEqual(skipped["optimizer_updates"], 1)
                progress = skipped
                continue
            seen.extend((epoch, index) for index in order[cursor:end])
            rates.append(schedule(progress["optimizer_updates"], 9, 2e-4, 0.03))
            # A restart serializes only progress and reconstructs the same order.
            progress = copy.deepcopy(advance(progress, end, size, False))
        validate_progress(progress, size, accumulation, epochs)
        self.assertEqual(set(seen), {(e, i) for e in range(3) for i in range(size)})
        self.assertEqual(len(seen), size * epochs)
        self.assertEqual(progress["optimizer_updates"], 9)
        self.assertEqual(progress["attempts"], 10)
        self.assertEqual(rates[-1], 0)
        self.assertNotEqual(epoch_order(size, 2026, 0), epoch_order(size, 2026, 1))

    def test_partial_accumulation_and_forged_cursor_rejected(self):
        for cursor, updates in [(3, 0), (8, 2), (0, 7)]:
            with self.assertRaises(ValueError):
                validate_progress(
                    {
                        "epoch": 0,
                        "cursor": cursor,
                        "optimizer_updates": updates,
                        "attempts": 9,
                    },
                    19,
                    8,
                    3,
                )

    def test_epoch_gate_rejects_nan_loss_and_unbound_receipts(self):
        gate = {
            "bundle_sha256": "a" * 64,
            "train_id": "B1",
            "epoch": 1,
            "panel": "T100",
            "score": 50.25,
            "prediction_sha256": "b" * 64,
            "epoch_checkpoint_sha256": "c" * 64,
        }
        validate_epoch_gate(gate, {"id": "B1"}, "a" * 64)
        for field, value in [
            ("score", float("nan")),
            ("score", 50.24),
            ("score", True),
            ("panel", "H150"),
            ("train_id", "B2"),
            ("epoch_checkpoint_sha256", ""),
        ]:
            with self.assertRaises(ValueError):
                validate_epoch_gate({**gate, field: value}, {"id": "B1"}, "a" * 64)


if __name__ == "__main__":
    unittest.main()
