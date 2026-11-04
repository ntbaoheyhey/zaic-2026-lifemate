import tempfile
import unittest
from types import SimpleNamespace

import test_audio_pipeline
import test_gates_v4
from test_baseline import CATALOG, FakeEnv, ScriptedBackend
from test_environment_context import CharacterTokenizer

from lifemate.asr import MLXASR, TransformersASR
from lifemate.pipeline import run_sample


class Speech:
    tokenizer = CharacterTokenizer()

    def __init__(self):
        self.contexts = []

    def transcribe(self, path, deadline=None, context=""):
        self.contexts.append(context)
        return "ASR_" + path.stem


class ContextEnv(FakeEnv):
    def __init__(self, name):
        super().__init__()
        self.name, self.state_reads = name, 0

    def get_state(self):
        self.state_reads += 1
        return {
            "light": {
                "devices": [{"name": self.name, "id": "SECRET_ID"}],
                "final_state": {"name": "SECRET_TARGET"},
            },
            "not_installed": {"name": "SECRET_OTHER_APP"},
        }


class LiveASRContextTests(unittest.TestCase):
    def test_same_initial_context_for_history_and_current_without_cross_sample_leak(
        self,
    ):
        fixtures = test_audio_pipeline.AudioTests()
        speech = Speech()
        with tempfile.TemporaryDirectory() as root:
            fixtures.make_files(root)
            for name in ("Phòng khách", "Bếp"):
                env = ContextEnv(name)
                backend = ScriptedBackend(['{"done":true}'])
                prediction, trace, _ = run_sample(
                    fixtures.row(),
                    "train",
                    root,
                    CATALOG,
                    env,
                    backend,
                    asr=speech,
                    asr_context_from_env=True,
                )
                self.assertEqual(env.state_reads, 1)
                self.assertEqual(speech.contexts[-2:], [name, name])
                self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
                self.assertFalse(trace["execution_error"])
                self.assertEqual(trace["asr_environment_context"]["token_budget"], 200)
                self.assertLessEqual(trace["asr_environment_context"]["tokens"], 200)
                self.assertNotIn("SECRET", str(backend.messages))
        self.assertEqual(speech.contexts, ["Phòng khách", "Phòng khách", "Bếp", "Bếp"])

    def test_default_never_reads_initial_state_or_adds_context(self):
        fixtures = test_audio_pipeline.AudioTests()
        speech = Speech()
        with tempfile.TemporaryDirectory() as root:
            fixtures.make_files(root)
            _, trace, _ = run_sample(
                fixtures.row(),
                "train",
                root,
                CATALOG,
                FakeEnv(),
                ScriptedBackend(['{"done":true}']),
                asr=speech,
            )
        self.assertEqual(speech.contexts, ["", ""])
        self.assertNotIn("asr_environment_context", trace)

    def test_cli_is_opt_in_and_pipeline_rejects_non_live_asr(self):
        parse = test_gates_v4.V4CliTests().parse_infer
        self.assertFalse(parse([]).asr_context_from_env)
        self.assertTrue(parse(["--asr-context-from-env"]).asr_context_from_env)
        with self.assertRaisesRegex(ValueError, "requires live ASR"):
            run_sample(
                test_audio_pipeline.AudioTests().row(),
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                ScriptedBackend([]),
                asr_context_from_env=True,
            )

    def test_context_uses_each_asr_backend_tokenizer(self):
        tokenizer = CharacterTokenizer()
        mlx = MLXASR.__new__(MLXASR)
        mlx.model = SimpleNamespace(_tokenizer=tokenizer)
        cuda = TransformersASR.__new__(TransformersASR)
        cuda.processor = SimpleNamespace(tokenizer=tokenizer)
        self.assertIs(mlx.tokenizer, tokenizer)
        self.assertIs(cuda.tokenizer, tokenizer)


if __name__ == "__main__":
    unittest.main()
