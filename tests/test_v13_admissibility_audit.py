import unittest

from v13_admissibility_audit import Tracker, audit_gold, audit_model, summarize

CATALOG = {
    "app.list": {"parameters": {"properties": {}}},
    "app.set": {
        "parameters": {
            "properties": {
                "item_id": {"type": "string", "x-ref": "app.items"},
                "mode": {"type": "string", "enum": ["on", "off"]},
            }
        }
    },
}


def action(ident):
    return {"name": "app.set", "arguments": {"item_id": ident}}


def xml(ident):
    return f"<tool_call><function=app.set><parameter=item_id>{ident}</parameter></function></tool_call>"


def fixture():
    read = {"name": "app.list", "arguments": {}}
    observation = {"ok": True, "items": [{"id": "a"}, {"id": "b"}]}
    item = {
        "request": "change",
        "history": [
            {"role": "assistant", "tool_calls": [read], "tool_results": [observation]}
        ],
    }
    return {
        "id": "train_fixture",
        "item": item,
        "steps": [{"action": action("a"), "result": {"ok": True}}],
    }


class AdmissibilityTests(unittest.TestCase):
    def test_no_target_or_future_result_in_candidates(self):
        sample = fixture()
        sample["steps"][0]["action"] = action("future")
        sample["steps"][0]["result"]["items"] = [{"id": "future"}]
        result = audit_gold(sample, CATALOG)
        self.assertFalse(result[0]["allowed"])

    def test_untyped_namespace_and_failed_observation_cannot_support(self):
        tracker = Tracker(CATALOG, {"request": "a", "history": []})
        tracker.observe({"name": "other.list"}, {"ok": True, "items": [{"id": "a"}]})
        tracker.observe({"name": "app.list"}, {"ok": False, "items": [{"id": "a"}]})
        self.assertEqual(
            tracker.candidates("app.set", "item_id"), ("unknown_xref", None)
        )

    def test_user_literal_preserved_without_gold_conditioning(self):
        sample = fixture()
        sample["item"]["request"] = "use user_22"
        tracker = Tracker(CATALOG, sample["item"])
        self.assertIn("user_22", tracker.candidates("app.set", "item_id")[1])
        self.assertNotIn("hidden", tracker.candidates("app.set", "item_id")[1])
        self.assertEqual(tracker.candidates("app.set", "mode"), ("enum", {"on", "off"}))

    def test_wrong_seen_value_remains_admissible(self):
        trace = {
            "trace": [
                {
                    "step": 0,
                    "model_output": xml("b"),
                    "executed": action("b"),
                    "result": {"ok": True},
                }
            ]
        }
        rows, counts = audit_model(fixture(), trace, CATALOG)
        self.assertEqual(counts["aligned_proposal"], 1)
        self.assertEqual(summarize(rows)["model:wrong:admissible"]["fields"], 1)

    def test_rejection_breaks_prefix_and_same_batch_observation_is_invisible(self):
        first = {
            "step": 0,
            "model_output": xml("bad"),
            "validation_error": "unknown ID",
        }
        second = {
            "step": 1,
            "model_output": xml("bad2"),
            "validation_error": "unknown ID",
        }
        rows, counts = audit_model(fixture(), {"trace": [first, second]}, CATALOG)
        self.assertEqual(summarize(rows)["model:wrong:excluded"]["fields"], 1)
        self.assertEqual(counts["unaligned_proposal"], 1)
        sample = fixture()
        reply = xml("a") + xml("future")
        events = [
            {
                "step": 0,
                "model_output": reply,
                "executed": action("a"),
                "result": {"ok": True, "items": [{"id": "future"}]},
            },
            {"step": 0, "model_output": reply, "validation_error": "future"},
        ]
        rows, _ = audit_model(sample, {"trace": events}, CATALOG)
        self.assertFalse(rows[1]["allowed"])
        self.assertNotIn("wrong", rows[1])

    def test_unpaired_history_fails_closed(self):
        sample = fixture()
        sample["item"]["history"][0]["tool_results"] = []
        with self.assertRaises(ValueError):
            Tracker(CATALOG, sample["item"])


if __name__ == "__main__":
    unittest.main()
