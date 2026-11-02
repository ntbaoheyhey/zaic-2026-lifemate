import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_native_agent import NativeBackend, xml

from lifemate import cli
from lifemate.argument_normalization import normalize_arguments
from lifemate.native_agent import parse_native_plan, run_agent
from lifemate.pipeline import run_sample

SCHEMA = {
    "type": "object",
    "properties": {
        "quantity": {"type": "integer", "minimum": 1},
        "ratio": {"type": "number", "maximum": 10},
        "enabled": {"type": "boolean"},
        "mode": {"type": "string", "enum": ["Quiet Mode", "ACTIVE"]},
    },
    "required": ["quantity", "enabled", "mode"],
    "additionalProperties": False,
}
CATALOG = {
    "demo.configure": {
        "name": "demo.configure",
        "description": "Synthetic configuration",
        "kind": "write",
        "parameters": SCHEMA,
    }
}
SAMPLE = {
    "request": "Synthetic configuration request",
    "context": {"installed_apps": {"demo": {"tools": ["demo.configure"]}}},
    "history": [],
}
PARENT_CONSTRAINTS = (
    {"allOf": [{"type": "object"}]},
    {"anyOf": [{"type": "object"}]},
    {"oneOf": [{"type": "object"}]},
    {"not": {"type": "array"}},
    {"if": {"type": "object"}, "then": {}},
    {"$ref": "#/$defs/config", "$defs": {"config": {"type": "object"}}},
    {"$dynamicRef": "#/$defs/config", "$defs": {"config": {"type": "object"}}},
    {"patternProperties": {"^(quantity|ratio)$": {"type": "number"}}},
)


class StrictEnv:
    """Synthetic runtime checks types/constraints independently of normalization."""

    def __init__(self):
        self.calls = []
        self.validations = []

    def validate(self, name, args):
        self.validations.append(copy.deepcopy(args))
        ok = (
            name == "demo.configure"
            and set(SCHEMA["required"]) <= args.keys()
            and type(args.get("quantity")) is int
            and args["quantity"] >= 1
            and type(args.get("enabled")) is bool
            and args.get("mode") in SCHEMA["properties"]["mode"]["enum"]
            and type(args.get("ratio", 0)) in (int, float)
            and args.get("ratio", 0) <= 10
        )
        return {"ok": ok, "error": "Synthetic schema constraint failed"}

    def call(self, name, args):
        self.calls.append({"name": name, "arguments": copy.deepcopy(args)})
        return {"ok": True}

    def get_tool_calls(self):
        return copy.deepcopy(self.calls)

    def get_state_hash(self):
        return "synthetic-state"


class NormalizationTests(unittest.TestCase):
    def test_numeric_strings_and_integral_floats(self):
        for raw, kind, expected in (
            (" 0042 ", "integer", 42),
            ("+12.0", "integer", 12),
            ("-2e2", "integer", -200),
            (7.0, "integer", 7),
            (".125", "number", 0.125),
            (" -0.5e1 ", "number", -5),
            ("9007199254740993.0", "integer", 9007199254740993),
        ):
            with self.subTest(raw=raw, kind=kind):
                result = normalize_arguments(raw, {"type": kind})
                self.assertEqual(result, expected)
                self.assertIs(type(result), type(expected))

    def test_invalid_lossy_and_nonfinite_numeric_strings_stay_invalid(self):
        for raw in (
            "2.5",
            "2.0000000000000000001",
            "1,000",
            "20 units",
            "",
            "NaN",
            "Infinity",
            "1e999999999",
            "1e-999999999",
            "true",
        ):
            with self.subTest(raw=raw):
                self.assertEqual(normalize_arguments(raw, {"type": "integer"}), raw)
        for raw in ("1e309", "1e-400", "0.123456789012345678901"):
            self.assertEqual(normalize_arguments(raw, {"type": "number"}), raw)
        self.assertIs(normalize_arguments(True, {"type": "integer"}), True)
        self.assertEqual(normalize_arguments(2.5, {"type": "integer"}), 2.5)

    def test_boolean_literals_only(self):
        for raw, expected in ((" TRUE ", True), ("false", False), ("FaLsE", False)):
            self.assertIs(normalize_arguments(raw, {"type": "boolean"}), expected)
        for raw in ("yes", "no", "1", "0", 1, 0, "", None):
            result = normalize_arguments(raw, {"type": "boolean"})
            self.assertEqual(result, raw)
            self.assertIs(type(result), type(raw))

    def test_enum_case_whitespace_and_ambiguity(self):
        schema = {"type": "string", "enum": ["Quiet Mode", "ACTIVE"]}
        for raw in (" quietmode ", "QUIET MODE", "Q u i e t\tM\no d e"):
            self.assertEqual(normalize_arguments(raw, schema), "Quiet Mode")
        self.assertEqual(normalize_arguments("unknown", schema), "unknown")
        ambiguous = {"enum": ["A B", "AB", "A B"]}
        self.assertEqual(normalize_arguments("a b", ambiguous), "a b")
        self.assertEqual(normalize_arguments("AB", ambiguous), "AB")
        self.assertEqual(normalize_arguments("ab", {"enum": ["A B", "A B"]}), "A B")
        self.assertEqual(normalize_arguments("1", {"enum": [1]}), "1")

    def test_recursive_copy_without_missing_defaults_or_unknown_changes(self):
        schema = {
            "type": "object",
            "properties": {
                "entries": {"type": "array", "items": {"type": "integer"}},
                "mapping": {
                    "type": "object",
                    "additionalProperties": {"type": "boolean"},
                },
                "missing": {"type": "integer", "default": 5},
            },
            "required": ["missing"],
        }
        raw = {"entries": ["2", "3.5"], "mapping": {"flag": "false"}, "unknown": " 12 "}
        before, schema_before = copy.deepcopy(raw), copy.deepcopy(schema)
        result = normalize_arguments(raw, schema)
        self.assertEqual(
            result,
            {"entries": [2, "3.5"], "mapping": {"flag": False}, "unknown": " 12 "},
        )
        self.assertEqual(raw, before)
        self.assertEqual(schema, schema_before)
        self.assertIsNot(result["entries"], raw["entries"])

    def test_unions_unknown_types_and_unresolved_schemas_are_conservative(self):
        for schema in (
            {},
            {"type": "string"},
            {"type": ["string", "integer"]},
            {"type": "integer", "$ref": "#/$defs/count"},
            {"oneOf": [{"type": "integer"}, {"type": "boolean"}]},
        ):
            self.assertEqual(normalize_arguments(" 004 ", schema), " 004 ")
        schema = {"type": ["integer", "null"]}
        self.assertIsNone(normalize_arguments(None, schema))
        self.assertEqual(normalize_arguments("4", schema), 4)
        self.assertEqual(normalize_arguments("null", schema), "null")
        self.assertEqual(
            normalize_arguments("-4", {"type": "integer", "minimum": 0}), -4
        )
        self.assertEqual(
            normalize_arguments("3", {"type": "integer", "enum": [1, 2]}), 3
        )

    def test_idempotent(self):
        raw = {
            "quantity": " +003 ",
            "ratio": "0.25",
            "enabled": "TRUE",
            "mode": "quietmode",
        }
        once = normalize_arguments(raw, SCHEMA)
        self.assertEqual(normalize_arguments(once, SCHEMA), once)


class NativeNormalizationTests(unittest.TestCase):
    def test_skipped_parent_schemas_preserve_native_scalar_decoding(self):
        for constraint in PARENT_CONSTRAINTS:
            catalog = copy.deepcopy(CATALOG)
            catalog["demo.configure"]["parameters"].update(constraint)
            for boolean in ("false", "TrUe"):
                with self.subTest(parent=constraint, boolean=boolean):
                    raw = xml(
                        "demo.configure",
                        quantity="3",
                        ratio="0.25",
                        enabled=boolean,
                        mode="ACTIVE",
                    )
                    expected = parse_native_plan(raw, catalog)
                    actual = parse_native_plan(raw, catalog, normalize_arguments=True)
                    self.assertEqual(actual, expected)
                    args = actual[0][0]["arguments"]
                    self.assertIs(type(args["quantity"]), int)
                    self.assertIs(type(args["ratio"]), float)
                    self.assertIs(type(args["enabled"]), bool)

    def test_skipped_parent_schemas_preserve_validation_execution_and_history(self):
        for constraint in PARENT_CONSTRAINTS:
            catalog = copy.deepcopy(CATALOG)
            catalog["demo.configure"]["parameters"].update(constraint)
            before = copy.deepcopy(catalog)
            observed = []
            for enabled in (False, True):
                with self.subTest(parent=constraint, enabled=enabled):
                    raw = xml(
                        "demo.configure",
                        quantity="3",
                        ratio="0.25",
                        enabled="false",
                        mode="ACTIVE",
                    )
                    backend, env = NativeBackend([raw, "Finished"]), StrictEnv()
                    prediction, trace = run_agent(
                        SAMPLE, catalog, env, backend, normalize_arguments=enabled
                    )
                    observed.append((prediction, backend.messages, backend.tools))
                    expected = {
                        "quantity": 3,
                        "ratio": 0.25,
                        "enabled": False,
                        "mode": "ACTIVE",
                    }
                    self.assertEqual(env.validations, [expected])
                    self.assertEqual(
                        prediction["tool_calls"],
                        [{"name": "demo.configure", "arguments": expected}],
                    )
                    self.assertEqual(env.get_tool_calls(), prediction["tool_calls"])
                    self.assertEqual(
                        trace["trace"][0]["executed"], prediction["tool_calls"][0]
                    )
            with self.subTest(parent=constraint):
                self.assertEqual(observed[0], observed[1])
            self.assertEqual(catalog, before)

    def test_skipped_parent_schemas_do_not_coerce_quoted_scalars_or_enums(self):
        for constraint in PARENT_CONSTRAINTS:
            catalog = copy.deepcopy(CATALOG)
            catalog["demo.configure"]["parameters"].update(constraint)
            raw = xml(
                "demo.configure", quantity='"3"', enabled='"false"', mode="quietmode"
            )
            with self.subTest(parent=constraint):
                self.assertEqual(
                    parse_native_plan(raw, catalog, normalize_arguments=True),
                    parse_native_plan(raw, catalog),
                )
                env = StrictEnv()
                prediction, trace = run_agent(
                    SAMPLE,
                    catalog,
                    env,
                    NativeBackend([raw, "Finished"]),
                    normalize_arguments=True,
                )
                self.assertEqual(
                    env.validations,
                    [{"quantity": "3", "enabled": "false", "mode": "quietmode"}],
                )
                self.assertEqual(prediction["tool_calls"], [])
                self.assertIn("validation_error", trace["trace"][0])

    def test_existing_typed_calls_and_prompts_are_unchanged_when_enabled(self):
        raw = xml(
            "demo.configure", quantity="3", ratio="0.25", enabled="false", mode="ACTIVE"
        )
        observed = []
        for enabled in (False, True):
            backend, env = NativeBackend([raw, "Finished"]), StrictEnv()
            prediction, _ = run_agent(
                SAMPLE, CATALOG, env, backend, normalize_arguments=enabled
            )
            self.assertEqual(len(prediction["tool_calls"]), 1)
            observed.append(
                (prediction, env.validations, backend.messages, backend.tools)
            )
        self.assertEqual(observed[0], observed[1])

    def test_compound_schemas_preserve_existing_native_json_decoding(self):
        for schema, value in (
            ({"type": ["object", "integer"]}, {"count": 1}),
            ({"type": ["array", "boolean"]}, [True]),
            ({"type": "integer", "allOf": [{"minimum": 0}]}, 3),
            ({"type": "integer", "$ref": "#/$defs/count"}, 3),
        ):
            catalog = {"demo.test": {"parameters": {"properties": {"value": schema}}}}
            raw = xml("demo.test", value=value)
            with self.subTest(schema=schema):
                expected = parse_native_plan(raw, catalog)
                actual = parse_native_plan(raw, catalog, normalize_arguments=True)
                self.assertEqual(actual, expected)
                self.assertIs(type(actual[0][0]["arguments"]["value"]), type(value))

    def test_enabled_runs_before_validation_and_records_actual_arguments(self):
        raw = xml(
            "demo.configure",
            quantity='"3"',
            ratio="+.5",
            enabled='"FALSE"',
            mode="QUIETMODE",
        )
        backend, env = NativeBackend([raw, "Finished"]), StrictEnv()
        before = copy.deepcopy(CATALOG)
        prediction, trace = run_agent(
            SAMPLE, CATALOG, env, backend, normalize_arguments=True
        )
        expected = {"quantity": 3, "ratio": 0.5, "enabled": False, "mode": "Quiet Mode"}
        self.assertEqual(env.validations, [expected])
        self.assertEqual(
            prediction["tool_calls"],
            [{"name": "demo.configure", "arguments": expected}],
        )
        self.assertEqual(trace["trace"][0]["executed"], prediction["tool_calls"][0])
        self.assertEqual(trace["trace"][0]["model_output"], raw)
        assistant = next(m for m in backend.messages[1] if m.get("tool_calls"))
        self.assertEqual(assistant["tool_calls"][0]["function"]["arguments"], expected)
        self.assertEqual(CATALOG, before)

    def test_default_and_explicit_off_preserve_control(self):
        raw = xml("demo.configure", quantity='"3"', enabled='"false"', mode="QUIETMODE")
        observed = []
        for options in ({}, {"normalize_arguments": False}):
            backend, env = NativeBackend([raw, "Finished"]), StrictEnv()
            prediction, trace = run_agent(SAMPLE, CATALOG, env, backend, **options)
            self.assertEqual(prediction["tool_calls"], [])
            self.assertIn("validation_error", trace["trace"][0])
            observed.append((env.validations, backend.messages, backend.tools))
        self.assertEqual(observed[0], observed[1])

    def test_validation_rejects_missing_extra_unknown_and_out_of_range(self):
        valid = {"quantity": "2", "enabled": "true", "mode": "quiet mode"}
        for name, args in (
            ("demo.configure", {**valid, "quantity": "-1"}),
            ("demo.configure", {**valid, "ratio": "11"}),
            ("demo.configure", {**valid, "quantity": "2.0000000000000000001"}),
            ("demo.configure", {**valid, "enabled": "yes"}),
            ("demo.configure", {**valid, "mode": "unknown"}),
            ("demo.configure", {k: v for k, v in valid.items() if k != "quantity"}),
            ("demo.configure", {**valid, "extra": "2"}),
            ("demo.unavailable", valid),
        ):
            with self.subTest(name=name, args=args):
                backend, env = (
                    NativeBackend([xml(name, **args), "Finished"]),
                    StrictEnv(),
                )
                prediction, trace = run_agent(
                    SAMPLE, CATALOG, env, backend, normalize_arguments=True
                )
                self.assertEqual(prediction["tool_calls"], [])
                self.assertIn("validation_error", trace["trace"][0])

    def test_actual_calls_survive_later_invalid_proposal(self):
        raw = xml("demo.configure", quantity="2", enabled="false", mode="active")
        raw += "\n" + xml(
            "demo.configure", quantity="-2", enabled="false", mode="active"
        )
        env = StrictEnv()
        prediction, trace = run_agent(
            SAMPLE,
            CATALOG,
            env,
            NativeBackend([raw, "Finished"]),
            normalize_arguments=True,
        )
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertIn("validation_error", trace["trace"][1])

    def test_pipeline_rejects_unsupported_controller_before_asr(self):
        for controller in ("baseline", "batch-reference", "batch-turns"):
            asr = Mock()
            with self.assertRaisesRegex(ValueError, "supports native only"):
                run_sample(
                    {},
                    "train",
                    ".",
                    CATALOG,
                    StrictEnv(),
                    Mock(),
                    controller=controller,
                    normalize_arguments=True,
                    asr=asr,
                )
            asr.assert_not_called()


class NormalizationCliTests(unittest.TestCase):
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
                        "--normalize-arguments",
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

    def test_cli_pipeline_provenance_default_and_strict_resume(self):
        row = {
            "id": "synthetic",
            "audio": "a.wav",
            "audio_text": "Synthetic request",
            "context": SAMPLE["context"],
            "history": [],
            "label": {"secret": "LABEL_NOT_INPUT"},
            "final_state": "STATE_NOT_INPUT",
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            (root / "train/train.jsonl").write_text(json.dumps(row) + "\n")
            for i, flags in enumerate(
                (
                    [],
                    ["--controller", "native"],
                    ["--controller", "native", "--normalize-arguments"],
                )
            ):
                output = root / f"run-{i}.jsonl"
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
                enabled = "--normalize-arguments" in flags
                call = xml(
                    "demo.configure",
                    quantity='"2"',
                    enabled='"false"',
                    mode="quietmode",
                )
                backend = NativeBackend(
                    [call, "Finished"] if flags else ['{"done":true}']
                )
                env = StrictEnv()
                factory = Mock(return_value=env)
                with (
                    patch("sys.argv", argv),
                    patch("lifemate.cli.select_rows", return_value=[row]),
                    patch("lifemate.cli.tools_from_catalog", return_value=CATALOG),
                    patch("lifemate.cli.declared_budget", return_value={}),
                    patch(
                        "lifemate.cli.load_runtime",
                        return_value=SimpleNamespace(ToolEnv=factory),
                    ),
                    patch(
                        "lifemate.backends.load_backend", return_value=backend
                    ) as load,
                    patch("builtins.print"),
                ):
                    cli.main()
                    factory.assert_called_once()
                    metadata = json.loads(output.with_suffix(".run.json").read_text())
                    self.assertIs(metadata["config"]["normalize_arguments"], enabled)
                    self.assertEqual(
                        metadata["config"]["controller"],
                        "native" if flags else "baseline",
                    )
                    self.assertEqual(len(env.calls), int(enabled))
                    self.assertNotIn("LABEL_NOT_INPUT", json.dumps(backend.messages))
                    self.assertNotIn("STATE_NOT_INPUT", json.dumps(backend.messages))
                    if flags:
                        if enabled:
                            argv.remove("--normalize-arguments")
                        else:
                            argv.append("--normalize-arguments")
                        argv.append("--resume")
                        load.reset_mock()
                        factory.reset_mock()
                        with self.assertRaisesRegex(
                            ValueError, "provenance mismatch: config"
                        ):
                            cli.main()
                        load.assert_not_called()
                        factory.assert_not_called()
