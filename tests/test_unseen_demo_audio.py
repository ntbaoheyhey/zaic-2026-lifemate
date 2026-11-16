"""Catalog-only gating and tool-group selection for v18 D1."""

import unittest
from unittest.mock import patch

from unseen_demo_audio import DemoSample, UnseenGroupBank, group_relevant, unseen_apps


class UnseenDemoTests(unittest.TestCase):
    def test_half_budget_is_conditional_and_restored_after_failure(self):
        sample = object.__new__(DemoSample)
        sample.train_apps = {"calendar"}
        sample.variant = "half"
        sample.config = {"fewshot_token_budget": 2048}
        row = {"context": {"installed_apps": ["calendar", "grocery"]}}

        def invoke(*args):
            self.assertEqual(sample.config["fewshot_token_budget"], 1024)
            return {"trace": {}}

        with patch("unseen_demo_audio.RetrievalSample.__call__", side_effect=invoke):
            result = sample(row, None)
        self.assertEqual(result["trace"]["demo_token_budget"], 1024)
        self.assertEqual(sample.config["fewshot_token_budget"], 2048)
        row["context"]["installed_apps"] = ["calendar"]
        with patch(
            "unseen_demo_audio.RetrievalSample.__call__", return_value={"trace": {}}
        ):
            result = sample(row, None)
        self.assertEqual(result["trace"]["demo_token_budget"], 2048)
        with (
            patch(
                "unseen_demo_audio.RetrievalSample.__call__", side_effect=RuntimeError
            ),
            self.assertRaises(RuntimeError),
        ):
            sample(row, None)
        self.assertEqual(sample.config["fewshot_token_budget"], 2048)

    def test_gate_uses_installed_apps_not_request_or_id(self):
        item = {
            "id": "arbitrary",
            "request": "grocery",
            "context": {
                "installed_apps": ["calendar"],
            },
        }
        self.assertFalse(unseen_apps(item, {"calendar"}))
        item["context"]["installed_apps"].append("grocery")
        self.assertEqual(unseen_apps(item, {"calendar"}), {"grocery"})

    def test_shared_group_accepts_other_app_and_rejects_empty(self):
        groups = {"food_delivery": "food", "grocery": "food", "calendar": "planning"}
        self.assertTrue(
            group_relevant(
                {"tool_names": ["food_delivery.search"]},
                {"grocery"},
                groups,
            )
        )
        self.assertFalse(
            group_relevant(
                {"tool_names": ["calendar.list"]},
                {"grocery"},
                groups,
            )
        )
        self.assertFalse(group_relevant({"tool_names": []}, {"grocery"}, groups))

    def test_seen_app_panel_keeps_original_candidate_order(self):
        bank = object.__new__(UnseenGroupBank)
        bank.train_apps = {"calendar"}
        bank.app_groups = {"calendar": "planning", "grocery": "food"}
        candidates = [
            {"id": "empty", "tool_names": []},
            {
                "id": "calendar",
                "tool_names": ["calendar.list"],
            },
        ]
        item = {"context": {"installed_apps": ["calendar"]}}
        with patch(
            "unseen_demo_audio.MMRQuotaBank.candidates", return_value=candidates
        ):
            self.assertIs(bank.candidates(item, set(), "source"), candidates)
            item["context"]["installed_apps"].append("grocery")
            self.assertEqual(bank.candidates(item, set(), "source"), candidates[1:])
