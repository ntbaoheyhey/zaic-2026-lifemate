"""Verify that rehearsal model stubs retain the selected source's real loaders."""

import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path

from fixtures import wav


class ModelStubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("C_REHEARSAL_CONTEXT"):
            raise unittest.SkipTest("Set C_REHEARSAL_CONTEXT to the source under test")
        import stubs
        import torch

        torch.set_num_threads(1)
        cls.stubs = stubs

    def make_asr(self, release_audio=False):
        asr = self.stubs.StubASR("normal", release_audio=release_audio)
        asr.row = {"id": "rehearsal_0000"}
        return asr

    def test_existing_mono_loader_and_batch_generation_are_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / f"clip-{i}.wav" for i in range(2)]
            for path in paths:
                wav(path)
            asr = self.make_asr()
            texts = asr.decode(paths, None, "")
            self.assertEqual(len(texts), 2)
            self.assertEqual(asr.generate_calls, 1)
            self.assertEqual(
                asr.features, [{"samples": 320, "dimensions": 1, "rate": 16000}] * 2
            )

    def test_legacy_waveform_rejection_is_not_stubbed_away(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.wav"
            wav(path, rate=8000)
            asr = self.make_asr()
            with self.assertRaises(ValueError):
                asr.decode([path], None, "")
            self.assertEqual(asr.generate_calls, 0)

    def test_release_loader_normalizes_and_retains_missing_clip_positions(self):
        if importlib.util.find_spec("v24_release_audio") is None:
            self.skipTest("Selected old context predates the release audio loader")
        with tempfile.TemporaryDirectory() as tmp:
            path, missing = Path(tmp) / "clip.wav", Path(tmp) / "absent.wav"
            wav(path, rate=8000, channels=2)
            asr = self.make_asr(release_audio=True)
            texts = asr.decode([missing, path], None, "")
            self.assertEqual(texts[0], "")
            self.assertTrue(texts[1])
            self.assertEqual(
                asr.features, [{"samples": 320, "dimensions": 1, "rate": 16000}]
            )
            self.assertEqual(asr.generate_calls, 1)

    def test_controlled_tokens_shrink_when_history_is_removed(self):
        tokenizer = self.stubs.ControlledTokenizer()
        history = {"role": "tool", "content": "invented " * 10000}
        current = {"role": "user", "content": "Rehearsal current task."}
        full = tokenizer.apply_chat_template([history, current])
        reduced = tokenizer.apply_chat_template([current])
        self.assertGreater(len(full), 16384)
        self.assertLess(len(reduced), 16384 - 256)
        self.assertEqual(tokenizer.observed[-1]["messages"], 1)

    def test_controlled_tokens_preserve_trimmed_content(self):
        tokenizer = self.stubs.ControlledTokenizer()
        text = "Invented request with Unicode: tiếng Việt."
        tokens = tokenizer.encode(text, add_special_tokens=False)
        self.assertEqual(tokenizer.decode(tokens), text)
        self.assertEqual(tokenizer.decode(tokens[:2]), text[:8])
        self.assertEqual(tokenizer.decode(tokens[-2:]), "".join(tokens[-2:]))

    @unittest.skipUnless(
        os.environ.get("C_REHEARSAL_TOKENIZER"), "Set an existing local tokenizer"
    )
    def test_native_wrapper_preserves_template_bytes_and_tokens(self):
        from lifemate.prompt_render import render_chat

        tokenizer = self.stubs.LocalTokenizer(os.environ["C_REHEARSAL_TOKENIZER"])
        messages = [{"role": "user", "content": "Rehearsal current task."}]
        for tokenize in (False, True):
            self.assertEqual(
                render_chat(tokenizer, messages, tokenize=tokenize),
                render_chat(tokenizer.native, messages, tokenize=tokenize),
            )
        self.assertEqual(len(tokenizer.observed), 2)

    @unittest.skipUnless(
        os.environ.get("C_REHEARSAL_TOKENIZER"), "Set an existing local tokenizer"
    )
    def test_native_scripted_completion_keeps_call_and_end_boundaries(self):
        backend = self.stubs.ControlledBudgetBackend()
        messages = [{"role": "user", "content": "Rehearsal current task."}]
        for reply in (
            self.stubs.wire("notes.create", {"content": "Rehearsal note."}),
            "",
        ):
            backend.tokenizer.reply = reply
            actual = backend.complete(messages, 256, time.monotonic() + 10, tools=[])
            self.assertEqual(actual, reply)
            self.assertEqual(backend.last_finish_reason, "stop")
            self.assertEqual(backend.context_truncations, [])


if __name__ == "__main__":
    unittest.main()
