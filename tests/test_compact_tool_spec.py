import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate import cli


class CompactCliTests(unittest.TestCase):
    def test_unsupported_controllers_fail_before_data_access(self):
        for controller in ("baseline", "batch-reference", "batch-turns"):
            with (
                self.subTest(controller=controller),
                patch(
                    "sys.argv",
                    [
                        "lifemate",
                        "infer",
                        "--root",
                        "/absent",
                        "--model",
                        "/absent",
                        "--output",
                        "/absent/out",
                        "--controller",
                        controller,
                        "--compact-tool-spec",
                    ],
                ),
                patch("sys.stderr", new_callable=io.StringIO) as error,
                patch("lifemate.cli.select_rows") as select,
                self.assertRaises(SystemExit) as raised,
            ):
                cli.main()
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("supports native only", error.getvalue())
            select.assert_not_called()

    def test_cli_to_real_pipeline_native_and_strict_resume(self):
        row = {
            "id": "synthetic",
            "audio": "a.wav",
            "audio_text": "Synthetic request",
            "context": item()["context"],
            "history": [],
            "label": {"secret": "LABEL_NOT_INPUT"},
        }
        catalog = copy.deepcopy(CATALOG)
        catalog["light.set"]["parameters"]["properties"]["id"]["description"] = (
            "Device ID"
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text(json.dumps(row) + "\n")
            outputs = []
            for flags in (
                [],
                ["--controller", "native"],
                ["--controller", "native", "--compact-tool-spec"],
            ):
                output = root / f"run-{len(outputs)}.jsonl"
                argv = [
                    "lifemate",
                    "infer",
                    "--root",
                    folder,
                    "--model",
                    folder,
                    "--output",
                    str(output),
                    *flags,
                ]
                backend = NativeBackend(["Finished" if flags else '{"done":true}'])
                runtime = SimpleNamespace(ToolEnv=lambda *a, **k: FakeEnv())
                with (
                    patch("sys.argv", argv),
                    patch("lifemate.cli.select_rows", return_value=[row]),
                    patch("lifemate.cli.tools_from_catalog", return_value=catalog),
                    patch("lifemate.cli.declared_budget", return_value={}),
                    patch("lifemate.cli.load_runtime", return_value=runtime) as loader,
                    patch(
                        "lifemate.backends.load_backend", return_value=backend
                    ) as load,
                    patch("builtins.print"),
                ):
                    cli.main()
                    loader.assert_called_once()
                    config = json.loads(output.with_suffix(".run.json").read_text())[
                        "config"
                    ]
                    self.assertEqual(
                        config["controller"], "native" if flags else "baseline"
                    )
                    self.assertEqual(
                        config["compact_tool_spec"], "--compact-tool-spec" in flags
                    )
                    trace = json.loads(output.with_suffix(".traces.jsonl").read_text())
                    self.assertFalse(trace["execution_error"])
                    self.assertNotIn("LABEL_NOT_INPUT", json.dumps(backend.messages))
                    if flags:
                        tool = next(
                            t["function"]
                            for t in backend.tools[0]
                            if t["function"]["name"] == "light.set"
                        )
                        self.assertEqual(
                            "description" in tool["parameters"]["properties"]["id"],
                            not config["compact_tool_spec"],
                        )
                    if config["compact_tool_spec"]:
                        argv.remove("--compact-tool-spec")
                        argv.append("--resume")
                        load.reset_mock()
                        with self.assertRaisesRegex(
                            ValueError, "provenance mismatch: config"
                        ):
                            cli.main()
                        load.assert_not_called()
                outputs.append(output)
