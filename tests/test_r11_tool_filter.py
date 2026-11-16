import copy
import unittest

from r11_tool_filter_benchmark import choose, metrics, split_ids
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate.native_agent import run_agent
from lifemate.tool_filter import ToolSetPredictor, available_tools, feature_text


class ToolFilterTest(unittest.TestCase):
    def test_schema_filter_keeps_safe_tool_and_default_prompt_unchanged(self):
        control = NativeBackend(["Finished"])
        variant = NativeBackend(["Finished"])
        run_agent(item(), CATALOG, FakeEnv(), control)
        run_agent(item(), CATALOG, FakeEnv(), variant, tool_filter_names={"light.list"})
        self.assertEqual(
            {t["function"]["name"] for t in control.tools[0]}, set(CATALOG)
        )
        self.assertEqual(
            {t["function"]["name"] for t in variant.tools[0]},
            {"light.list", "sys.ask_missing_info"},
        )
        self.assertEqual(control.messages, variant.messages)

    def setUp(self):
        self.catalog = {
            "notes.create": {"kind": "write"},
            "notes.list": {"kind": "read"},
            "mail.send": {"kind": "write"},
            "sys.ask_missing_info": {"kind": "meta"},
        }
        self.item = {
            "request": "tạo ghi chú",
            "history": [],
            "context": {
                "installed_apps": {"notes": {"tools": ["notes.create", "notes.list"]}}
            },
        }

    def test_query_excludes_labels_hidden_environment_and_uninstalled_apps(self):
        baseline = feature_text(self.item, {"notes": {"title": "danh sách"}})
        poisoned = copy.deepcopy(self.item)
        poisoned.update(label="SECRET", final_state="SECRET")
        poisoned["context"]["label"] = "SECRET"
        changed = feature_text(
            poisoned,
            {
                "notes": {"title": "danh sách", "final_state": {"title": "SECRET"}},
                "mail": {"title": "SECRET"},
                "_meta": {"title": "SECRET"},
            },
        )
        self.assertEqual(baseline, changed)
        self.assertNotIn("SECRET", changed)

    def test_ranking_excludes_self_and_preserves_only_available_tools(self):
        examples = [
            {"id": "self", "text": "tạo ghi chú", "tools": ["mail.send"]},
            {
                "id": "other",
                "text": "tạo ghi chú",
                "tools": ["notes.create", "mail.send"],
            },
        ]
        predictor = ToolSetPredictor(examples, self.catalog)
        allowed = available_tools(self.item, self.catalog)
        selected = predictor.select(
            predictor.ranks("tạo ghi chú", allowed, "self"), allowed, "knn"
        )
        self.assertEqual(selected, {"notes.create", "sys.ask_missing_info"})

    def test_read_expansion_learned_from_training_not_all_catalog_reads(self):
        examples = [
            {"id": str(i), "text": "ghi chú", "tools": ["notes.create", "notes.list"]}
            for i in range(2)
        ]
        predictor = ToolSetPredictor(examples, self.catalog)
        selected = predictor.select(([{"notes.create"}], []), set(self.catalog), "knn")
        self.assertEqual(
            selected, {"notes.create", "notes.list", "sys.ask_missing_info"}
        )

    def test_classifier_cannot_silently_run_without_weights(self):
        with self.assertRaises(ValueError):
            ToolSetPredictor([], self.catalog).select(
                ([], []), set(self.catalog), "clf"
            )

    def test_selection_must_pass_micro_and_macro_recall(self):
        common = {
            "method": "knn",
            "k": 1,
            "m": 1,
            "mean_catalog_fraction": 0.1,
            "mean_size": 2,
        }
        self.assertIsNone(
            choose([{**common, "recall": 0.96, "macro_recall_nonempty": 0.9}])
        )
        self.assertIsNone(
            choose([{**common, "recall": 0.94, "macro_recall_nonempty": 0.99}])
        )

    def test_empty_samples_do_not_inflate_recall(self):
        result = metrics(
            [set(), set()], [{"notes.create"}, set()], [set(self.catalog)] * 2, 4
        )
        self.assertEqual(result["recall"], 0)
        self.assertEqual(result["macro_recall_nonempty"], 0)

    def test_split_excludes_both_train_heldout_partitions(self):
        held = [f"h{i}" for i in range(150)]
        dev = [f"d{i}" for i in range(152)]
        original = {"partitions": {"train": ["fit", "loss", *held]}}
        prepared = {"partitions": {"train": ["fit", *held], "train-heldout": ["loss"]}}
        fit, _, _ = split_ids(
            original, prepared, {"ids": held}, {"partitions": {"dev-A": dev}}
        )
        self.assertEqual(fit, ["fit"])
        prepared["partitions"]["train"].append("loss")
        with self.assertRaises(ValueError):
            split_ids(original, prepared, {"ids": held}, {"partitions": {"dev-A": dev}})


if __name__ == "__main__":
    unittest.main()
