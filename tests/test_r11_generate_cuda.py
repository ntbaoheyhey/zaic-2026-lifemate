import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from r11_expansion_protocol import task_records
from r11_generate_cuda import (
    RUNTIME_PROFILE,
    SamplingModel,
    generate_task,
    verify_bundle,
    warmup_generation,
)
from r11_rationalize import digest


class CudaGenerationTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {"shopping.add": {}, "sys.ask_missing_info": {}}
        self.row = {
            "id": "train_0001",
            "audio": "train/audio/a.wav",
            "audio_text": "Thêm táo",
            "history": [],
            "context": {"installed_apps": {"shopping": {"tools": ["shopping.add"]}}},
            "label": {
                "tool_calls": [{"name": "shopping.add", "arguments": {"name": "táo"}}]
            },
        }
        self.tasks = task_records([self.row], [self.row["id"]], self.catalog)

    def test_sampling_override_is_local_and_preserves_deadline(self):
        model = Mock()
        model.device = "cuda:0"
        wrapped = SamplingModel(model)
        stops = object()
        wrapped.generate(
            "tokens",
            do_sample=False,
            max_new_tokens=256,
            stopping_criteria=stops,
            eos_token_id=[2, 3],
        )
        self.assertEqual(wrapped.device, "cuda:0")
        args, kwargs = model.generate.call_args
        self.assertEqual(args, ("tokens",))
        self.assertTrue(kwargs["do_sample"])
        self.assertEqual(
            (kwargs["temperature"], kwargs["top_p"], kwargs["top_k"]), (0.7, 0.9, 0)
        )
        self.assertIs(kwargs["stopping_criteria"], stops)
        self.assertEqual(kwargs["max_new_tokens"], 256)
        self.assertEqual(kwargs["eos_token_id"], [2, 3])
        wrapped("prefix", use_cache=True)
        model.assert_called_once_with("prefix", use_cache=True)

    def test_synthetic_warmup_clears_cache_even_when_it_fails(self):
        backend = Mock()
        warmup_generation(backend)
        self.assertEqual(backend.start_sample.call_count, 4)
        self.assertEqual(backend.complete.call_count, 3)
        for call, count in zip(
            backend.complete.call_args_list, [64, 1024, 4096], strict=True
        ):
            self.assertEqual(call.args, ([{"role": "user", "content": "0 " * count}],))
            self.assertEqual(call.kwargs["max_tokens"], 2)
            self.assertNotIn("tools", call.kwargs)
        backend.reset_mock()
        backend.complete.side_effect = RuntimeError("failed compilation")
        with self.assertRaisesRegex(RuntimeError, "failed compilation"):
            warmup_generation(backend)
        self.assertEqual(backend.start_sample.call_count, 2)

    def test_one_environment_per_rollout_and_actual_calls(self):
        env = Mock()
        env.get_tool_calls.return_value = [
            {"name": "shopping.add", "arguments": {"name": "táo"}}
        ]
        env.get_state_hash.return_value = {"shopping": "hash"}
        runtime = SimpleNamespace(ToolEnv=Mock(return_value=env))
        backend = Mock()
        prediction = {
            "tool_calls": env.get_tool_calls(),
            "state_hash": env.get_state_hash(),
        }
        with patch(
            "r11_generate_cuda.run_sample", return_value=(prediction, {}, None)
        ) as run:
            result = generate_task(
                self.tasks[0], Path("data"), runtime, self.catalog, backend, None
            )
        runtime.ToolEnv.assert_called_once_with(
            "train", "train_0001", root=Path("data")
        )
        backend.start_sample.assert_called_once_with()
        self.assertEqual(result["prediction"], prediction)
        self.assertNotIn("metrics", result)
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertIs(run.call_args.args[4], env)
        altered = {"tool_calls": [], "state_hash": env.get_state_hash()}
        with (
            patch("r11_generate_cuda.run_sample", return_value=(altered, {}, None)),
            self.assertRaisesRegex(ValueError, "actual environment"),
        ):
            generate_task(
                self.tasks[0], Path("data"), runtime, self.catalog, backend, None
            )

    def make_bundle(self, root, tasks):
        data = root / "data/train"
        data.mkdir(parents=True, exist_ok=True)
        (data / "train_tools_catalog.json").write_text(
            json.dumps({"apps": [{"tools": [{"name": name} for name in self.catalog]}]})
        )
        (data / "train.jsonl").write_text(json.dumps(self.tasks[0]["sample"]) + "\n")
        (root / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks))
        manifest = {
            "ids": ["train_0001"],
            "runtime_profile": RUNTIME_PROFILE,
            "timeout": 30,
            "sampling": {
                "do_sample": True,
                "temperature": 0.7,
                "top_p": 0.9,
                "top_k": 0,
            },
            "files_sha256": {
                str(p.relative_to(root)): digest(p)
                for p in root.rglob("*")
                if p.is_file() and p.name != "generation.json"
            },
        }
        (root / "generation.json").write_text(json.dumps(manifest))

    def test_bundle_rejects_unpinned_files_partial_and_label_leaks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_bundle(root, self.tasks)
            self.assertEqual(len(verify_bundle(root)[1]), 4)
            (root / "secret.txt").write_text("unexpected")
            with self.assertRaisesRegex(ValueError, "contents"):
                verify_bundle(root)
            (root / "secret.txt").unlink()
            self.make_bundle(root, self.tasks[:3])
            with self.assertRaisesRegex(ValueError, "four complete"):
                verify_bundle(root)
            tasks = copy.deepcopy(self.tasks)
            tasks[0]["sample"]["label"] = {"final_state": {}}
            self.make_bundle(root, tasks)
            with self.assertRaisesRegex(ValueError, "sanitized input"):
                verify_bundle(root)


if __name__ == "__main__":
    unittest.main()
