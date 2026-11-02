"""E9 prompt/routing contracts, using synthetic calls rather than model inference."""

import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_argument_normalization import CATALOG as NORMALIZATION_CATALOG
from test_argument_normalization import SAMPLE, StrictEnv
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate import cli
from lifemate.native_agent import (
    SYSTEM,
    SYSTEM_ASK_POLICY_FIX,
    build_messages,
    run_agent,
)
from lifemate.pipeline import run_sample


class AskPolicyFixTests(unittest.TestCase):
    def test_default_off_preserves_original_prompt_and_execution(self):
        sample = item()
        expected = (
            SYSTEM
            + "\nCURRENT CONTEXT:\n"
            + json.dumps(
                {"installed_apps": ["light"]}, ensure_ascii=False, separators=(",", ":")
            )
        )
        self.assertEqual(build_messages(sample)[0]["content"], expected)
        outputs = []
        for options in ({}, {"ask_policy_fix": False}):
            backend = NativeBackend([xml("light.set", id="l1", power="on"), "Finished"])
            prediction, trace = run_agent(
                sample, CATALOG, FakeEnv(), backend, **options
            )
            outputs.append(
                (prediction, trace["stop_reason"], backend.messages, backend.tools)
            )
        self.assertEqual(*outputs)
        self.assertNotIn(SYSTEM_ASK_POLICY_FIX, outputs[0][2][0][0]["content"])

    def test_enabled_policy_has_required_only_grounding_and_last_call_rules(self):
        sample = item()
        sample["history"] = [
            {"role": "user", "text": "Earlier input"},
            {
                "role": "assistant",
                "tool_calls": [{"name": "light.list", "arguments": {}}],
                "tool_results": [{"ok": True, "devices": [{"id": "l1"}]}],
            },
        ]
        before = copy.deepcopy(sample)
        control = build_messages(sample)
        enabled = build_messages(sample, ask_policy_fix=True)
        self.assertEqual(enabled[1:], control[1:])
        self.assertEqual(
            enabled[0]["content"].replace("\n" + SYSTEM_ASK_POLICY_FIX, "", 1),
            control[0]["content"],
        )
        for clause in (
            "chỉ hỏi khi còn thiếu argument thuộc required",
            "input/yêu cầu, context, history và kết quả read",
            "gọi và đọc kết quả trước khi quyết định hỏi",
            "vẫn không suy ra được",
            "Không hỏi cho argument optional",
            "Không đoán hoặc bịa",
            "Hoàn tất mọi phần độc lập đã đủ thông tin trước",
            "ở cuối chuỗi tool call",
        ):
            self.assertIn(clause, enabled[0]["content"])
        self.assertEqual(sample, before)

    def test_read_write_then_ask_preserves_actual_calls_and_observations(self):
        catalog = copy.deepcopy(CATALOG)
        catalog["light.list"]["kind"] = "read"
        catalog["light.set"]["kind"] = "write"
        catalog["light.set"]["parameters"]["required"] = ["id", "power"]
        catalog["light.set"]["parameters"]["properties"]["id"]["x-ref"] = (
            "light.devices"
        )
        actions = [
            {"name": "light.list", "arguments": {}},
            {"name": "light.set", "arguments": {"id": "l1", "power": "on"}},
            {
                "name": "sys.ask_missing_info",
                "arguments": {"tool_name": "light.set", "params": ["id"]},
            },
        ]
        original = copy.deepcopy(catalog)
        backend = NativeBackend([xml(a["name"], **a["arguments"]) for a in actions])
        env = FakeEnv()
        prediction, trace = run_agent(
            item(), catalog, env, backend, ask_policy_fix=True
        )
        self.assertEqual(prediction["tool_calls"], actions)
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(trace["stop_reason"], "ask_missing_info")
        self.assertEqual(trace["executed_call_count"], 3)
        self.assertEqual(
            json.loads(backend.messages[1][-1]["content"])["devices"][0]["id"], "l1"
        )
        self.assertEqual(catalog, original)

    def test_flag_does_not_rewrite_calls_or_override_ask_continues(self):
        # Even a scripted policy violation must retain actual calls, not fake success.
        actions = [
            xml("sys.ask_missing_info", tool_name="light.set", params=["id"]),
            xml("light.set", id="l1", power="on"),
            "Finished",
        ]
        for enabled in (False, True):
            with self.subTest(ask_continues=enabled):
                backend = NativeBackend(actions)
                prediction, trace = run_agent(
                    item(),
                    CATALOG,
                    FakeEnv(),
                    backend,
                    ask_policy_fix=True,
                    ask_continues=enabled,
                )
                self.assertEqual(len(prediction["tool_calls"]), 2 if enabled else 1)
                self.assertEqual(
                    trace["stop_reason"],
                    "final_text" if enabled else "ask_missing_info",
                )
                self.assertIn(SYSTEM_ASK_POLICY_FIX, backend.messages[0][0]["content"])

    def test_ask_policy_and_argument_normalization_remain_independent(self):
        raw = xml("demo.configure", quantity='"3"', enabled='"FALSE"', mode="QUIETMODE")
        for normalize in (False, True):
            observed = []
            for ask in (False, True):
                with self.subTest(normalize=normalize, ask=ask):
                    backend, env = NativeBackend([raw, "Finished"]), StrictEnv()
                    prediction, trace = run_agent(
                        SAMPLE,
                        NORMALIZATION_CATALOG,
                        env,
                        backend,
                        normalize_arguments=normalize,
                        ask_policy_fix=ask,
                    )
                    observed.append((prediction, env.validations, trace["stop_reason"]))
                    self.assertEqual(len(prediction["tool_calls"]), int(normalize))
                    self.assertEqual(
                        SYSTEM_ASK_POLICY_FIX in backend.messages[0][0]["content"],
                        ask,
                    )
            self.assertEqual(*observed)

    def test_pipeline_rejects_other_controllers_before_input_or_asr(self):
        for controller in ("baseline", "batch-reference", "batch-turns"):
            with (
                self.subTest(controller=controller),
                patch("lifemate.pipeline.make_input") as make,
                patch("lifemate.pipeline.transcribe_row") as transcribe,
                self.assertRaisesRegex(
                    ValueError, "ask-policy-fix supports native only"
                ),
            ):
                run_sample(
                    {},
                    "train",
                    ".",
                    {},
                    FakeEnv(),
                    None,
                    controller=controller,
                    ask_policy_fix=True,
                    asr=object(),
                )
            make.assert_not_called()
            transcribe.assert_not_called()

    def test_cli_rejects_other_controllers_before_data_access(self):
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
                        "--ask-policy-fix",
                    ],
                ),
                patch("sys.stderr", new_callable=io.StringIO) as error,
                patch("lifemate.cli.select_rows") as select,
                self.assertRaises(SystemExit) as raised,
            ):
                cli.main()
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("--ask-policy-fix supports native only", error.getvalue())
            select.assert_not_called()

    def test_cli_pipeline_native_provenance_default_and_no_labels(self):
        row = {
            "id": "synthetic",
            "audio": "a.wav",
            "audio_text": "Synthetic request",
            "context": item()["context"],
            "history": [],
            "label": {"secret": "LABEL_NOT_INPUT"},
            "final_state": "STATE_NOT_INPUT",
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text(json.dumps(row) + "\n")
            for index, flags in enumerate(
                (
                    [],
                    ["--controller", "native"],
                    ["--controller", "native", "--ask-policy-fix"],
                    ["--controller", "native", "--normalize-arguments"],
                    [
                        "--controller",
                        "native",
                        "--ask-policy-fix",
                        "--normalize-arguments",
                    ],
                )
            ):
                output = root / f"run-{index}.jsonl"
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
                env = FakeEnv()
                make_env = Mock(return_value=env)
                with (
                    self.subTest(flags=flags),
                    patch("sys.argv", argv),
                    patch("lifemate.cli.select_rows", return_value=[row]),
                    patch("lifemate.cli.tools_from_catalog", return_value=CATALOG),
                    patch("lifemate.cli.declared_budget", return_value={}),
                    patch(
                        "lifemate.cli.load_runtime",
                        return_value=SimpleNamespace(ToolEnv=make_env),
                    ),
                    patch(
                        "lifemate.backends.load_backend", return_value=backend
                    ) as load,
                    patch("lifemate.native_agent.run_agent", wraps=run_agent) as native,
                    patch("builtins.print"),
                ):
                    cli.main()
                    make_env.assert_called_once_with(
                        "train", "synthetic", root=root.resolve()
                    )
                    config = json.loads(output.with_suffix(".run.json").read_text())[
                        "config"
                    ]
                    self.assertEqual(
                        config["controller"], "native" if flags else "baseline"
                    )
                    self.assertIs(config["ask_policy_fix"], "--ask-policy-fix" in flags)
                    self.assertIs(
                        config["normalize_arguments"], "--normalize-arguments" in flags
                    )
                    if flags:
                        native.assert_called_once()
                        for option in ("ask_policy_fix", "normalize_arguments"):
                            self.assertIs(
                                native.call_args.kwargs.get(option, False),
                                config[option],
                            )
                    else:
                        native.assert_not_called()
                    self.assertEqual(
                        SYSTEM_ASK_POLICY_FIX in backend.messages[0][0]["content"],
                        config["ask_policy_fix"],
                    )
                    for secret in ("LABEL_NOT_INPUT", "STATE_NOT_INPUT"):
                        self.assertNotIn(secret, json.dumps(backend.messages))
                    trace = json.loads(output.with_suffix(".traces.jsonl").read_text())
                    self.assertFalse(trace["execution_error"])
                    if config["ask_policy_fix"]:
                        argv.remove("--ask-policy-fix")
                        argv.append("--resume")
                        load.reset_mock()
                        with self.assertRaisesRegex(
                            ValueError, "provenance mismatch: config"
                        ):
                            cli.main()
                        load.assert_not_called()
