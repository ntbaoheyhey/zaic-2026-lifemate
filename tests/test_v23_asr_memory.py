import contextlib
import sys
import time
import types
import unittest
from unittest.mock import Mock, patch

from v22_release_asr import BatchedASR


class AllocationFailure(RuntimeError):
    pass


class ASRMemoryTests(unittest.TestCase):
    def setUp(self):
        self.asr = BatchedASR.__new__(BatchedASR)
        self.asr.device = "cuda"
        self.asr.model = Mock()
        self.cuda = types.SimpleNamespace(
            OutOfMemoryError=AllocationFailure, empty_cache=Mock()
        )
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(
            patch.dict(sys.modules, {"torch": types.SimpleNamespace(cuda=self.cuda)})
        )

    def test_success_keeps_batch_and_moves_weights_out_before_return(self):
        texts = ["one", "two", "three"]
        with patch.object(self.asr, "_decode_batch", return_value=texts) as decode:
            self.assertIs(self.asr.decode(["a", "b", "c"], None, ""), texts)
        decode.assert_called_once_with(["a", "b", "c"], None, "")
        self.assertEqual(
            [c.args for c in self.asr.model.to.call_args_list], [("cuda",), ("cpu",)]
        )
        self.assertEqual(self.cuda.empty_cache.call_count, 2)

    def test_oom_splits_only_failed_batches_preserving_order_and_deadline(self):
        deadline = time.monotonic() + 10
        def decode(paths, observed_deadline, context):
            self.assertEqual((observed_deadline, context), (deadline, ""))
            if len(paths) > 2:
                raise AllocationFailure("fixture")
            return list(paths)
        with patch.object(self.asr, "_decode_batch", side_effect=decode) as batch:
            self.assertEqual(
                self.asr.decode(list("abcde"), deadline, ""), list("abcde")
            )
        self.assertEqual(
            [c.args[0] for c in batch.call_args_list],
            [list("abcde"), list("ab"), list("cde"), ["c"], list("de")],
        )
        self.asr.model.to.assert_called_with("cpu")

    def test_single_clip_oom_and_other_errors_propagate_after_cleanup(self):
        for error, paths in [(AllocationFailure("full"), ["a"]),
                             (ValueError("bad audio"), ["a", "b"])]:
            with self.subTest(error=type(error).__name__), patch.object(
                self.asr, "_decode_batch", side_effect=error
            ) as batch, self.assertRaises(type(error)):
                self.asr.decode(paths, None, "")
            batch.assert_called_once()
            self.asr.model.to.assert_called_with("cpu")

    def test_deadline_never_extends_for_retries_and_cpu_has_no_cuda_actions(self):
        with patch.object(self.asr, "_decode_batch") as batch:
            with self.assertRaises(TimeoutError):
                self.asr.decode(["a", "b"], time.monotonic() - 1, "")
            batch.assert_not_called()
        self.asr.device = "cpu"
        self.asr.model.reset_mock()
        self.cuda.empty_cache.reset_mock()
        with patch.object(self.asr, "_decode_batch", return_value=["text"]):
            self.assertEqual(self.asr.decode(["a"], None, ""), ["text"])
        self.asr.model.to.assert_not_called()
        self.cuda.empty_cache.assert_not_called()


if __name__ == "__main__":
    unittest.main()
