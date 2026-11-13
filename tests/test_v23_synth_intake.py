import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v23_synth_intake import (
    audit_pass,
    call_only_render,
    check_entry,
    check_text_duplicates,
    intake,
    row_contract,
    sha,
    text_key,
    validate_batch,
)


class SynthIntakeTests(unittest.TestCase):
    def test_batch_names_preserve_sources_and_skip_malformed_entries(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bus = root / "outputs/handoff/v22"
            bus.mkdir(parents=True)
            (bus / "C2A.json").write_text(
                json.dumps(
                    {
                        "synth_batches": [
                            {"batch": "../bad"},
                            {"batch": "c01"},
                            {"batch": "b01"},
                        ]
                    }
                )
            )
            (bus / "A2C.json").write_text("{}")
            (root / "empty.jsonl").write_text("")
            (bus / "datasets.json").write_text(
                json.dumps(
                    {
                        "template_sha256": hashlib.sha256(b"fixture").hexdigest(),
                        "pools": {
                            name: {
                                "messages": "empty.jsonl",
                                "messages_sha256": sha(root / "empty.jsonl"),
                            }
                            for name in ("GOLD_ALL", "REPLAY_PUBLIC", "REPLAY_MASKED")
                        },
                    }
                )
            )
            fake = SimpleNamespace(
                AutoTokenizer=SimpleNamespace(
                    from_pretrained=lambda *a, **kw: SimpleNamespace(
                        chat_template="fixture"
                    )
                )
            )
            with (
                patch.dict("sys.modules", {"transformers": fake}),
                patch("v23_synth_intake.tools_from_catalog", return_value={}),
                patch(
                    "v23_synth_intake.check_entry", return_value=([self.row], [], "pin")
                ) as checked,
                patch(
                    "v23_synth_intake.validate_batch",
                    return_value=([self.row], [], [], {}),
                ),
            ):
                result = intake(root, root, root, 16384)
                self.assertEqual(
                    [r["status"] for r in result["batches"]],
                    [
                        "REJECTED",
                        "LOCAL_PASS_PENDING_PRIVATE_UPLOAD",
                        "LOCAL_PASS_PENDING_PRIVATE_UPLOAD",
                    ],
                )
                self.assertEqual(
                    [r["batch"] for r in result["batches"]], ["b01", "c01", "b01"]
                )
                self.assertEqual(
                    [r["dataset_batch"] for r in result["batches"]],
                    ["b01", "b02", "b03"],
                )
                self.assertEqual(
                    len(json.loads((bus / "A2C.json").read_text())["synth_feedback"]), 1
                )
                intake(root, root, root, 16384)
                self.assertEqual(checked.call_count, 2)

    def test_missing_request_is_a_batch_rejection(self):
        with self.assertRaisesRegex(TypeError, "Missing user"):
            text_key({"messages": [{"role": "assistant", "content": ""}]})

    def setUp(self):
        self.spec = {"name": "grocery.search", "parameters": {"type": "object"}}
        self.catalog = {self.spec["name"]: self.spec}
        self.row = {
            "id": "invented-one",
            "parent_id": "invented-one",
            "kind": "program",
            "function_masked": False,
            "messages": [
                {
                    "role": "system",
                    "content": 'Rules\nCURRENT CONTEXT:\n{"installed_apps":["grocery"]}',
                },
                {"role": "user", "content": "Find my invented shopping item"},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": "grocery.search", "arguments": {}}}
                    ],
                },
                {"role": "assistant", "content": ""},
            ],
            "tools": [{"type": "function", "function": self.spec}],
        }

    def test_audit_requires_eighteen_of_twenty(self):
        for value in ("18/20", "19/20", "20/20"):
            self.assertTrue(audit_pass(value))
        for value in ("17/20", "18/19", "21/20", True, None):
            self.assertFalse(audit_pass(value))

    def test_normalized_duplicate_ignores_punctuation_case_and_spacing(self):
        other = copy.deepcopy(self.row)
        other["messages"][1]["content"] = " FIND my invented shopping item!!! "
        self.assertEqual(text_key(self.row), text_key(other))

    def test_history_only_noise_is_allowed_only_with_its_clean_parent(self):
        clean = copy.deepcopy(self.row)
        clean["view"] = "clean"
        clean["messages"].insert(1, {"role": "user", "content": "earlier request"})
        noisy = copy.deepcopy(clean)
        noisy.update(id="invented-one:noisy", view="noisy")
        noisy["messages"][1]["content"] = "earlier recognition error"
        check_text_duplicates([clean, noisy], set())
        with self.assertRaisesRegex(ValueError, "duplicate normalized"):
            check_text_duplicates([clean, noisy], {text_key(clean)})
        noisy["parent_id"] = "unrelated"
        with self.assertRaisesRegex(ValueError, "outside a noisy pair"):
            check_text_duplicates([clean, noisy], set())
        noisy["parent_id"] = clean["parent_id"]
        noisy["messages"][1]["content"] = "earlier request!!!"
        with self.assertRaisesRegex(ValueError, "outside a noisy pair"):
            check_text_duplicates([clean, noisy], set())

    def test_historical_prose_is_preserved_but_not_supervised(self):
        row = copy.deepcopy(self.row)
        row["messages"][1:1] = [
            {"role": "user", "content": "earlier request"},
            {"role": "assistant", "content": "Earlier answer and historical actions"},
        ]
        row_contract(row, self.catalog)
        original = copy.deepcopy(row)
        exact = {
            "text": "exact rendering",
            "input_ids": list(range(8)),
            "labels": [-100, 1, 2, -100, 4, 5, -100, 7],
            "spans": [
                {"message_index": 2, "start": 1, "end": 3},
                {"message_index": 4, "start": 4, "end": 6},
                {"message_index": 5, "start": 7, "end": 8},
            ],
        }
        with patch("v23_synth_intake.render_trajectory", return_value=exact):
            rendered = call_only_render(row, None, 16384)
        self.assertEqual(row, original)
        self.assertEqual(rendered["input_ids"], list(range(8)))
        self.assertEqual(rendered["labels"], [-100, -100, -100, -100, 4, 5, -100, 7])
        self.assertEqual(rendered["masked_history_message_indices"], [2])
        self.assertEqual([s["message_index"] for s in rendered["spans"]], [4, 5])

    def test_real_test_ancestry_and_forged_specs_fail(self):
        for mutation in ("id", "parent_id"):
            row = copy.deepcopy(self.row)
            row[mutation] = "public_fixture"
            with self.assertRaisesRegex(ValueError, "Test data"):
                row_contract(row, self.catalog)
        row = copy.deepcopy(self.row)
        row["tools"][0]["function"]["parameters"] = {}
        with self.assertRaisesRegex(ValueError, "catalog"):
            row_contract(row, self.catalog)

    def test_installed_app_specs_and_call_only_targets(self):
        row_contract(self.row, self.catalog)
        extra = {**self.catalog, "grocery.checkout": {"name": "grocery.checkout"}}
        with self.assertRaisesRegex(ValueError, "specifications are missing"):
            row_contract(self.row, extra)
        row = copy.deepcopy(self.row)
        row["messages"][2]["content"] = "unrequested assistant explanation"
        with self.assertRaisesRegex(ValueError, "terminal EOS only"):
            row_contract(row, self.catalog)

    def test_reference_and_hold_duplicates_fail_before_rendering(self):
        with self.assertRaisesRegex(ValueError, "duplicate normalized"):
            validate_batch([self.row], [], {text_key(self.row)}, self.catalog, None)
        hold = copy.deepcopy(self.row)
        hold["id"] = hold["parent_id"] = "hold-one"
        with self.assertRaisesRegex(ValueError, "overlap"):
            validate_batch([self.row], [hold], set(), self.catalog, None)

    def test_pin_and_row_count_are_verified_before_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            accepted, hold = root / "accepted.jsonl", root / "hold.jsonl"
            accepted.write_text(json.dumps(self.row) + "\n")
            hold.write_text(
                "".join(
                    json.dumps({**self.row, "id": f"hold-{n}"}) + "\n"
                    for n in range(100)
                )
            )
            entry = {
                "path": accepted.name,
                "hold_path": hold.name,
                "rows": 1,
                "sha256": sha(accepted),
                "audit": "19/20",
                "leak_check": "pass",
            }
            self.assertEqual(len(check_entry(entry, root)[0]), 1)
            accepted.write_text(accepted.read_text() + "\n")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                check_entry(entry, root)

    def test_overlength_rows_are_counted_and_never_truncated(self):
        self.row["validation_row"] = {"meta": {"family": "lookup_act"}}

        class Tokenizer:
            def encode(self, text, **_):
                return list(range(len(text)))

            def decode(self, ids):
                return "<|im_end|>"

        long = copy.deepcopy(self.row)
        long.update(id="long-one", parent_id="long-one")
        long["messages"][1]["content"] = "long " * 20

        def render(_, messages, **kwargs):
            return "grocery.search<|im_end|>" + messages[1]["content"]

        def trajectory(messages, tools, tokenizer, **kwargs):
            text = render(tokenizer, messages)
            return {
                "text": text,
                "input_ids": tokenizer.encode(text),
                "labels": [-100] * (len(text) - 1) + [1],
                "spans": [
                    {"message_index": 3, "start": len(text) - 1, "end": len(text)}
                ],
            }

        with (
            patch("v23_synth_intake.PUBLIC_APPS", {"grocery"}),
            patch("v23_synth_intake.render_chat", render),
            patch("v23_synth_intake.render_trajectory", trajectory),
        ):
            retained, _, _, report = validate_batch(
                [long, self.row], [], set(), self.catalog, Tokenizer(), 80
            )
        self.assertEqual([r["id"] for r in retained], [self.row["id"]])
        self.assertEqual(report["distribution"]["family"], {"lookup_act": 1})
        self.assertEqual(
            report["overlength_dropped"], [{"id": "long-one", "tokens": 124}]
        )


if __name__ == "__main__":
    unittest.main()
