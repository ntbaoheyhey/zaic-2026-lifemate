import copy
import unittest

from r11_cuda_pilot_core import train_steps, validate_config
from test_r11_cuda_probe import AVAILABLE, CudaProbeTests


def configuration():
    return {
        "updates": 2,
        "accumulation": 2,
        "checkpoint_steps": [1, 2],
        "seed": 2026,
        "peak_lr": 1e-5,
        "seconds": 60,
    }


class PilotConfigurationTests(unittest.TestCase):
    def test_fixed_budget_rejects_expansion_and_loss_selection_boundaries(self):
        config = configuration()
        validate_config(config)
        for change in (
            {"updates": 65},
            {"seconds": 2401},
            {"checkpoint_steps": [1]},
            {"peak_lr": 2e-5},
            {"seed": 7},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_config({**config, **change})


@unittest.skipUnless(AVAILABLE, "Pinned CUDA dependencies tested in CPU Docker")
class CudaPilotCoreTests(unittest.TestCase):
    setUp = CudaProbeTests.setUp

    def data(self):
        return [([1, 2, 3, 4, 5, 6], 3) for _ in range(6)], [
            f"train_{i}" for i in range(6)
        ]

    def test_actual_two_updates_and_predetermined_exports_preserve_frozen_model(self):
        from r11_cuda_probe import tensor_fingerprint

        examples, ids = self.data()
        frozen = tensor_fingerprint(self.model.named_parameters())
        snapshots = []
        progress = train_steps(
            self.model,
            self.trained,
            examples,
            ids,
            configuration(),
            on_checkpoint=lambda p, o: snapshots.append(copy.deepcopy(p)),
        )
        self.assertEqual([p["optimizer_steps"] for p in snapshots], [1, 2])
        self.assertEqual([p["cursor"] for p in snapshots], [2, 4])
        self.assertEqual(progress["trained_tokens"], 12)
        self.assertTrue(progress["finished"])
        self.assertEqual(len(set(progress["sampled_ids"])), 4)
        self.assertEqual(frozen, tensor_fingerprint(self.model.named_parameters()))
        self.assertTrue(all(p.grad is None for p in self.model.parameters()))

    def test_invalid_unsampled_row_is_rejected_before_any_update(self):
        import torch

        examples, ids = self.data()
        examples[-1] = ([1, 2], 2)
        before = {key: value.detach().clone() for key, value in self.trained.items()}
        with self.assertRaisesRegex(ValueError, "completion mask"):
            train_steps(
                self.model,
                self.trained,
                examples,
                ids,
                configuration(),
                on_checkpoint=lambda *_: self.fail("Unexpected checkpoint"),
            )
        self.assertTrue(all(torch.equal(before[k], p) for k, p in self.trained.items()))

    def test_deadline_and_nonfinite_gradient_cannot_export_partial_update(self):
        import torch

        examples, ids = self.data()
        before = {key: value.detach().clone() for key, value in self.trained.items()}
        ticks = iter([0.0, 0.0, 61.0])
        with self.assertRaises(TimeoutError):
            train_steps(
                self.model,
                self.trained,
                examples,
                ids,
                configuration(),
                on_checkpoint=lambda *_: self.fail("Unexpected checkpoint"),
                clock=lambda: next(ticks),
            )
        parameter = next(iter(self.trained.values()))
        handle = parameter.register_hook(lambda gradient: gradient * float("nan"))
        try:
            with self.assertRaisesRegex(ValueError, "gradients invalid"):
                train_steps(
                    self.model,
                    self.trained,
                    examples,
                    ids,
                    configuration(),
                    on_checkpoint=lambda *_: self.fail("Unexpected checkpoint"),
                )
        finally:
            handle.remove()
        self.assertTrue(all(torch.equal(before[k], p) for k, p in self.trained.items()))
        self.assertTrue(all(p.grad is None for p in self.model.parameters()))
