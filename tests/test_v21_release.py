import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import v21_release as release


class ReleaseTests(unittest.TestCase):
    def fixture(self, directory, *, nested=False):
        root = Path(directory) / "input"
        folder = root / "public_test" if nested else root
        (folder / "zaic_tools").mkdir(parents=True)
        (folder / "zaic_tools/__init__.py").write_text("# fixture")
        (folder / "public_test_tools_catalog.json").write_text("{}")
        (folder / "audio").mkdir()
        rows = []
        for i in range(3):
            ref = f"audio/sample{i}.wav"
            (folder / ref).write_bytes(b"fixture")
            rows.append(
                {"id": f"public_{i}", "audio": ref, "context": {}, "history": []}
            )
        path = folder / "public_test.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return root, rows

    def test_official_flat_and_nested_inputs_use_three_audio_records(self):
        for nested in (True, False):
            with self.subTest(nested=nested), tempfile.TemporaryDirectory() as d:
                root, _ = self.fixture(d, nested=nested)
                with patch.object(
                    release,
                    "verify_release",
                    return_value=({"status": "source-only"}, None),
                ):
                    result = release.run(
                        d, root, Path(d) / "result.jsonl", structure_only=True
                    )
                self.assertEqual(result["samples"], 3)
                self.assertFalse(result["model_loaded"])
                self.assertFalse((Path(d) / "result.jsonl").exists())

    def test_hidden_or_gold_fields_and_duplicate_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root, rows = self.fixture(d)
            layout = release.input_layout(root)
            runtime = release.runtime_root(layout, Path(d) / "runtime")
            variants = [
                dict(rows[0], audio_text="gold"),
                dict(rows[0], label={}),
                dict(
                    rows[0],
                    history=[
                        {"role": "user", "audio": rows[0]["audio"], "text": "gold"}
                    ],
                ),
            ]
            for row in variants:
                layout["input"].write_text(json.dumps(row) + "\n")
                with self.assertRaises(ValueError):
                    release.visible_rows(layout, runtime)
            layout["input"].write_text((json.dumps(rows[0]) + "\n") * 2)
            with self.assertRaisesRegex(ValueError, "Duplicate|distinct"):
                release.visible_rows(layout, runtime)

    def test_paths_cannot_escape_through_names_or_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "package"
            root.mkdir()
            (root / "linked").symlink_to(Path(d))
            for name in ("../outside", "/tmp/outside", "linked/outside"):
                with self.assertRaisesRegex(ValueError, "escapes"):
                    release.contained(root, name)

    def test_source_only_package_cannot_infer(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            script = root / "package/scripts/v21_release.py"
            script.parent.mkdir(parents=True)
            script.write_text("# source")
            meta = {
                "format": "v21-solution2",
                "base_model": release.BASE,
                "inference_transform": release.TRANSFORM,
                "watchdog_seconds": 30,
                "context_limit": 16384,
                "status": "source-only",
                "source_sha256": {
                    "package/scripts/v21_release.py": release.sha(script)
                },
            }
            (root / "release.json").write_text(json.dumps(meta))
            with patch.object(release, "__file__", str(script)):
                release.verify_release(root, weights=False)
                with self.assertRaisesRegex(ValueError, "sealed promoted BEST"):
                    release.verify_release(root)
                script.write_text("# altered")
                with self.assertRaisesRegex(ValueError, "changed"):
                    release.verify_release(root, weights=False)

    def test_dispatch_uses_the_measured_handler_and_parent_watchdog(self):
        with tempfile.TemporaryDirectory() as d:
            root, _ = self.fixture(d)
            spec = {"controller": {"fewshot_token_budget": 0}}
            meta = {"best_id": "selected", "model_spec_sha256": "a" * 64}
            (Path(d) / "release.json").write_text("{}")
            with (
                patch.object(release, "verify_release", return_value=(meta, spec)),
                patch.object(release, "check_runtime"),
                patch.object(release, "HardWatchdog") as watchdog,
                patch.object(release, "RunStore") as store,
                patch.object(release, "run_guarded_samples") as run,
            ):
                watchdog.return_value.load_seconds = []
                result = release.run(d, root, Path(d) / "out.jsonl")
            self.assertEqual(result["samples"], 3)
            self.assertIs(watchdog.call_args.args[0], release.G1AudioSample)
            self.assertEqual(watchdog.call_args.kwargs["seconds"], 30)
            settings = watchdog.call_args.args[1]
            self.assertEqual(settings["cuda_dtype"], "float16")
            self.assertIsNone(settings["initial_state_hashes"])
            self.assertIsNone(settings["fewshot"])
            self.assertEqual(len(run.call_args.args[0]), 3)
            self.assertFalse(store.call_args.kwargs["resume"])
