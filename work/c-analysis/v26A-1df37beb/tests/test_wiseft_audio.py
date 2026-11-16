"""Numerical endpoints and full-delta soup regression tests."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from wiseft_audio import copy_soup, interpolate


class WiseFTTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch
        except ImportError as error:
            raise unittest.SkipTest("PyTorch is optional in the CPU suite") from error
        if not hasattr(torch, "tensor"):
            raise unittest.SkipTest("PyTorch is absent from this environment")

    def test_identity_and_full_delta_soup(self):
        import torch

        base = torch.tensor([2.0, -4.0], dtype=torch.float16)
        main = torch.tensor([6.0, 8.0], dtype=torch.float16)
        second = torch.tensor([-2.0, 2.0], dtype=torch.float16)
        self.assertTrue(torch.equal(interpolate(base, main, None, (1, 0)), main))
        self.assertTrue(torch.equal(interpolate(base, main, None, (0, 0)), base))
        self.assertTrue(
            torch.equal(
                interpolate(base, main, second, (0.5, 0.5)),
                torch.tensor([2.0, 5.0], dtype=torch.float16),
            )
        )
        self.assertTrue(
            torch.equal(
                interpolate(base, main, None, (0.5, 0)),
                torch.tensor([4.0, 2.0], dtype=torch.float16),
            )
        )

    def test_rejects_mismatched_architecture(self):
        import torch

        with self.assertRaises(ValueError):
            interpolate(torch.ones(2), torch.ones(3), None, (0.5, 0))
        with self.assertRaises(ValueError):
            interpolate(torch.ones(2), torch.ones(2), None, (1.5, 0))

    def test_soup_chunks_preserve_bits_and_bound_temporary_inputs(self):
        from unittest.mock import patch

        import torch

        generator = torch.Generator().manual_seed(2026)
        for shape in ((73,), (17, 29), (3, 11, 13), ()):
            for dtype in (torch.float16, torch.bfloat16):
                main = (torch.randn(shape, generator=generator) * 100).to(dtype)
                second = (torch.randn(shape, generator=generator) * 100).to(dtype)
                expected = interpolate(main, main, second, (0.5, 0.5))
                actual = torch.empty_like(main)
                sizes = []

                def observe(base, main, second, coefficients, sizes=sizes):
                    sizes.append(main.numel())
                    return interpolate(base, main, second, coefficients)

                with patch("wiseft_audio.interpolate", side_effect=observe):
                    copy_soup(actual, main, second, chunk_elements=23)
                self.assertTrue(
                    torch.equal(actual.view(torch.int16), expected.view(torch.int16))
                )
                self.assertLessEqual(max(sizes), 23)

    def test_soup_chunks_preserve_strided_views_and_half_extremes(self):
        import torch

        main = torch.tensor(
            [65504, -65504, 0, -0.0, 2**-24, -(2**-24), 1, -1], dtype=torch.float16
        )
        main = main.repeat(11, 1).T
        second = main.flip(0)
        storage = torch.full((11, 8), 42.0, dtype=torch.float16)
        actual = storage.T
        expected = interpolate(main, main, second, (0.5, 0.5))
        copy_soup(actual, main, second, chunk_elements=7)
        self.assertTrue(
            torch.equal(
                actual.contiguous().view(torch.int16),
                expected.contiguous().view(torch.int16),
            )
        )

    def test_soup_rejects_shape_or_budget_before_mutating(self):
        import torch

        actual = torch.full((3, 4), 42.0)
        for second, budget in ((torch.zeros(3, 5), 8), (torch.zeros(3, 4), 0)):
            with self.assertRaises(ValueError):
                copy_soup(actual, torch.zeros(3, 4), second, chunk_elements=budget)
            self.assertTrue(torch.equal(actual, torch.full((3, 4), 42.0)))


class BatchRuntimeTests(unittest.TestCase):
    def test_startup_failure_is_reported_without_exception_payload(self):
        import json

        from wiseft_audio import worker_loop

        class Connection:
            def __init__(self):
                self.sent = []
                self.closed = False

            def send(self, value):
                self.sent.append(value)

            def close(self):
                self.closed = True

        def missing_module(settings):
            raise ModuleNotFoundError("private sample or credential text")

        connection = Connection()
        worker_loop(connection, {}, factory=missing_module)
        self.assertTrue(connection.closed)
        self.assertEqual(len(connection.sent), 1)
        result = connection.sent[0]
        self.assertFalse(result["ready"])
        self.assertEqual(result["startup_error"]["type"], "ModuleNotFoundError")
        self.assertEqual(
            result["startup_error"]["frames"][-1]["function"], "missing_module"
        )
        self.assertNotIn("private sample", json.dumps(result))
        self.assertNotIn(str(Path(__file__).parent), json.dumps(result))

    def test_reuses_root_within_panel_and_restarts_between_splits(self):
        from unittest.mock import patch

        from wiseft_audio import BatchFactory

        class Worker:
            def __init__(self, handler, settings, startup):
                self.settings = settings
                self.load_seconds = []
                self.closed = False

            def configure(self, settings):
                self.settings = settings
                return {"variant": settings["variant"]}

            def close(self, final):
                self.closed = True

        base = {
            "root": "first",
            "split": "train",
            "initial_state_hashes": {"a": "x"},
            "config": {"timeout": 30},
        }
        with patch("wiseft_audio.WiseWatchdog", Worker):
            factory = BatchFactory({"base": "base", "main": "main"})
            factory(None, base)
            initial = factory.worker
            factory.variant = "identity"
            factory(None, {**base, "root": "second"})
            self.assertIs(factory.worker, initial)
            self.assertEqual(initial.settings["root"], "first")
            factory.variant = "a050"
            factory(
                None,
                {
                    **base,
                    "root": "public",
                    "split": "public_test",
                    "initial_state_hashes": None,
                },
            )
            self.assertTrue(initial.closed)
            self.assertIsNot(factory.worker, initial)
            self.assertEqual(factory.worker.settings["root"], "public")
