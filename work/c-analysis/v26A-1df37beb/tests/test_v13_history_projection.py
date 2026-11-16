"""Artificial archived records only; no ToolEnv or model construction."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from v13_effect_pilot import FAMILIES, build_spec, canonical, rank, render_request
from v13_history_projection import project, transform


def fixture(tool="smart_home.light_set", before="on", ident="artificial"):
    record = {"id": "record-1", "name": 'Tên "đặc biệt"\nDòng 2'}
    if tool == "smart_home.light_set":
        record.update(type="light", state={"power": before})
    elif tool == "door_lock.set_lock":
        record["locked"] = before
    elif tool == "household_chores.assign":
        record["assignee"] = "Lan"
    else:
        record["status"] = "active"
    slot = {
        "tool": tool,
        "target_id": record["id"],
        "source_id": ident,
        "slot_id": "slot-" + ident,
        "archived_name": record["name"],
        "archived_type": record.get("type"),
    }
    observed = {"ok": True, FAMILIES[tool][2]: [record], "members": ["Lan", "Minh"]}
    spec = build_spec(slot, observed)
    return {
        "ok": True,
        "source_id": ident,
        "slot_id": slot["slot_id"],
        "sealed": {
            "spec": spec,
            "spec_sha256": rank(canonical(spec)),
            "task": {
                "request": render_request(spec),
                "history": [{"role": "user", "text": "Prior statement."}],
                "context": {"timezone": "UTC"},
            },
        },
        "actual_calls": [spec["read"], spec["write"]],
        "read_result": observed,
        "write_result": {"ok": True, "item": spec["expected"]},
        "hash_before": "before",
        "hash_after_read": "before",
        "hash_after_write": "after",
        "final_hash": "after",
    }


class HistoryProjectionTests(unittest.TestCase):
    def setUp(self):
        self.templates = {
            name: {
                "history": "Exact selector {name}.",
                "request": "Use the prior selector; action value {assignee}.",
            }
            for name in [
                "light_on",
                "light_off",
                "lock_true",
                "lock_false",
                "chore",
                "subscription",
            ]
        }

    def test_all_six_forms_preserve_history_context_targets_and_input_immutability(
        self,
    ):
        for tool, before in [
            ("smart_home.light_set", "on"),
            ("smart_home.light_set", "off"),
            ("door_lock.set_lock", True),
            ("door_lock.set_lock", False),
            ("household_chores.assign", None),
            ("subscriptions.cancel", None),
        ]:
            with self.subTest(tool=tool, before=before):
                entry = fixture(tool, before)
                original = copy.deepcopy(entry)
                control, history, reference, proof = transform(entry, self.templates)
                self.assertEqual(entry, original)
                self.assertEqual(
                    set(history), {"id", "audio_text", "context", "history"}
                )
                self.assertEqual(history["context"], control["context"])
                self.assertEqual(history["history"][:-1], control["history"])
                self.assertEqual(history["history"][-1]["role"], "user")
                self.assertIn('\\"đặc biệt\\"\\nDòng 2', history["history"][-1]["text"])
                self.assertNotIn("Dòng 2", history["audio_text"])
                self.assertEqual(reference["tool_calls"], entry["actual_calls"])
                self.assertEqual(reference["state_hash"], "after")
                self.assertEqual(proof["spec_sha256"], entry["sealed"]["spec_sha256"])
                self.assertTrue(proof["valid"])

    def test_ambiguity_or_changed_original_reference_refuses(self):
        for change in ["duplicate-name", "request", "spec", "final-state", "call"]:
            entry = fixture()
            if change == "duplicate-name":
                other = copy.deepcopy(entry["read_result"]["devices"][0])
                other["id"] = "other"
                entry["read_result"]["devices"].append(other)
            elif change == "request":
                entry["sealed"]["task"]["request"] += " changed"
            elif change == "spec":
                entry["sealed"]["spec"]["selector"]["name"] = "changed"
            elif change == "final-state":
                entry["final_hash"] = "changed"
            else:
                entry["actual_calls"] = []
            with self.subTest(change=change), self.assertRaises(ValueError):
                transform(entry, self.templates)

    def test_failed_slots_are_retained_without_replacements(self):
        good = fixture(ident="one")
        bad = fixture(ident="two")
        bad["ok"] = False
        results = project([good, bad], self.templates, {"one", "two"})
        self.assertEqual(len(results), 2)
        self.assertTrue(results[0]["evidence"]["valid"])
        self.assertFalse(results[1]["evidence"]["valid"])
        self.assertIsNone(results[1]["history"])
        self.assertEqual(results[1]["evidence"]["source_id"], "two")
        excluded = project([good], self.templates, set())
        self.assertEqual(
            excluded[0]["evidence"]["error"]["message"], "ineligible_source"
        )
        with self.assertRaisesRegex(ValueError, "distinct_fixed"):
            project([good, good], self.templates, {"one"})

    def test_returned_inputs_and_references_do_not_alias_archived_values(self):
        entry = fixture()
        original = copy.deepcopy(entry)
        control, history, reference, _ = transform(entry, self.templates)
        control["context"]["timezone"] = "changed"
        history["history"][0]["text"] = "changed"
        reference["tool_calls"][1]["arguments"]["power"] = "changed"
        self.assertEqual(entry, original)


if __name__ == "__main__":
    unittest.main()
