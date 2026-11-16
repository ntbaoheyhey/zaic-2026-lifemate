import copy
import unittest
from unittest.mock import patch

from v26_g1_seeds import (
    checked_replay,
    contextual_noise_views,
    free_text_fields,
    list_choice_candidates,
    noise_candidates,
    noisy_query_context,
)


class G1SeedsTest(unittest.TestCase):
    def fixture(self):
        call = {"name": "contacts.search", "arguments": {"query": "Bác Lan"}}
        catalog = {
            "contacts.search": {
                "kind": "read",
                "parameters": {"properties": {"query": {"type": "string"}}},
            }
        }
        row = {
            "id": "train_0001",
            "audio": "audio/train_0001/a.wav",
            "audio_text": "Nếu rảnh thì gọi Bác Lan.",
            "history": [],
            "label": {"tool_calls": [call], "final_state": {"app": {"saved": True}}},
        }
        error = {
            "clip": row["audio"],
            "source_id": row["id"],
            "asr_source": "W-PM",
            "gold_span": "Lan",
            "asr_span": "Lâm",
            "gold_chars": [21, 24],
            "number_format_equivalent": False,
        }
        return row, catalog, error

    def test_noise_changes_only_witnessed_argument_span(self):
        row, catalog, error = self.fixture()
        before = copy.deepcopy(row)
        values = noise_candidates(row, catalog, [(4, error)])
        self.assertEqual(row, before)
        self.assertEqual(len(values), 1)
        self.assertEqual(values[0]["corrupted_query"], "Bác Lâm")
        self.assertEqual(values[0]["corrupted_transcript"], "Nếu rảnh thì gọi Bác Lâm.")
        self.assertEqual(values[0]["error_line"], 4)
        self.assertTrue(values[0]["own_clip_error"])
        self.assertTrue(values[0]["requires_D_format_and_execution"])

    def test_donor_cannot_replace_unrelated_name(self):
        row, catalog, error = self.fixture()
        error["gold_span"] = "Dũng"
        self.assertEqual(noise_candidates(row, catalog, [(1, error)]), [])

    def test_free_text_excludes_dates_references_enums_and_writes(self):
        row, catalog, _ = self.fixture()
        call = row["label"]["tool_calls"][0]
        call["arguments"].update(date="2026-11-01", item_id="c1", category="a")
        catalog[call["name"]]["parameters"]["properties"].update(
            date={"type": "string"},
            item_id={"type": "string", "x-ref": "contacts.contacts"},
            category={"type": "string", "enum": ["a"]},
        )
        self.assertEqual(free_text_fields(call, catalog), ["query"])
        catalog[call["name"]]["kind"] = "write"
        self.assertEqual(free_text_fields(call, catalog), [])

    def test_context_noise_preserves_target_error_and_deduplicates_views(self):
        row, catalog, error = self.fixture()
        row["history"] = [
            {"role": "user", "audio": "history.wav", "audio_text": "Mở lịch giúp tôi."}
        ]
        candidate = noise_candidates(row, catalog, [(1, error)])[0]
        transcripts = {
            "W-PM": {
                row["audio"]: row["audio_text"],
                "history.wav": "Mỡ lịch giúp tôi.",
            },
            "ASR2": {
                row["audio"]: row["audio_text"],
                "history.wav": "Mỡ lịch giúp tôi.",
            },
        }
        before = copy.deepcopy(candidate)
        views = contextual_noise_views(row, candidate, transcripts)
        self.assertEqual(candidate, before)
        self.assertEqual(len(views), 2)
        self.assertEqual(views[0]["context_transcripts"], {})
        self.assertEqual(
            views[1]["context_transcripts"], {"history.wav": "Mỡ lịch giúp tôi."}
        )
        for view in views:
            self.assertEqual(
                view["corrupted_transcript"], candidate["corrupted_transcript"]
            )
            self.assertEqual(view["query_candidate_id"], candidate["id"])
            self.assertNotIn(row["audio"], view["context_transcripts"])

    def test_single_turn_does_not_count_duplicate_asr_contexts(self):
        row, catalog, error = self.fixture()
        candidate = noise_candidates(row, catalog, [(1, error)])[0]
        views = contextual_noise_views(
            row, candidate, {"W-PM": {row["audio"]: "noise"}}
        )
        self.assertEqual(len(views), 1)

    def test_query_context_uses_observed_noise_outside_the_selected_query(self):
        result = noisy_query_context(
            "Nếu rảnh thì gọi Bác Lan.",
            "Nếu rãnh thì gọi Bác Lân.",
            [4, 6],
            "Bác Lâm",
        )
        self.assertEqual(result, "Nếu rãnh thì gọi Bác Lâm.")
        self.assertIsNone(noisy_query_context("gọi Bác Lan", "", [1, 3], "Bác Lâm"))

    def test_ambiguous_query_boundary_is_not_guessed(self):
        self.assertIsNone(
            noisy_query_context("gọi Bác Lan", "một hai ba", [1, 3], "Bác Lâm")
        )

    def test_crossfit_contexts_can_vary_independently_across_train_clips(self):
        row, catalog, error = self.fixture()
        row["history"] = [
            {"role": "user", "audio": "old.wav", "audio_text": "Mở lịch."}
        ]
        candidate = noise_candidates(row, catalog, [(1, error)])[0]
        values = contextual_noise_views(
            row,
            candidate,
            {
                "W-PM": {
                    row["audio"]: "Nếu rãnh thì gọi Bác Lan.",
                    "old.wav": "Mỡ lịch.",
                }
            },
        )
        self.assertEqual(len(values), 4)
        self.assertTrue(all("Bác Lâm" in v["corrupted_transcript"] for v in values))

    def test_list_choice_can_bind_a_returned_phone_used_downstream(self):
        row, catalog, _ = self.fixture()
        row["label"]["tool_calls"].append(
            {"name": "phone.call", "arguments": {"phone_number": "0900000001"}}
        )
        trajectory = {
            "steps": [
                {
                    "action": row["label"]["tool_calls"][0],
                    "result": {
                        "contacts": [
                            {"id": "c1", "phone": "0900000001"},
                            {"id": "c2", "phone": "0900000002"},
                        ]
                    },
                }
            ]
        }
        values = list_choice_candidates(row, trajectory, catalog)
        self.assertEqual(values[0]["gold_selected_ids"], ["c1"])

    def test_list_choice_requires_a_visible_id_used_downstream(self):
        row, catalog, _ = self.fixture()
        row["label"]["tool_calls"].append(
            {"name": "phone.call", "arguments": {"contact_id": "c1"}}
        )
        trajectory = {
            "steps": [
                {
                    "action": row["label"]["tool_calls"][0],
                    "result": {"contacts": [{"id": "c1", "name": "Bác Lan"}]},
                }
            ]
        }
        values = list_choice_candidates(row, trajectory, catalog)
        self.assertEqual(values[0]["gold_selected_ids"], ["c1"])
        row["label"]["tool_calls"][1]["arguments"]["contact_id"] = "not-visible"
        self.assertEqual(list_choice_candidates(row, trajectory, catalog), [])

    def test_replay_checks_full_final_state_and_call_receipt(self):
        row, catalog, _ = self.fixture()

        class Env:
            def __init__(self):
                self.state = {"app": {"saved": False}, "untouched": {"value": 2}}

            def get_state(self):
                return self.state

            def get_tool_calls(self):
                return row["label"]["tool_calls"]

        env = Env()

        def run(*args):
            env.state = {"app": {"saved": True}, "untouched": {"value": 2}}
            return {"steps": [{"action": row["label"]["tool_calls"][0]}]}

        with patch("v26_g1_seeds.replay", side_effect=run):
            result = checked_replay(row, catalog, lambda _: env)
        receipt = result["state_receipt"]
        self.assertEqual(
            receipt["actual_final_sha256"], receipt["expected_final_sha256"]
        )
        self.assertTrue(receipt["real_toolenv"])

        def mismatch(*args):
            env.state = {"app": {"saved": True}, "untouched": {"value": 3}}
            return {"steps": []}

        with (
            patch("v26_g1_seeds.replay", side_effect=mismatch),
            self.assertRaisesRegex(ValueError, "differs from gold"),
        ):
            checked_replay(row, catalog, lambda _: env)


if __name__ == "__main__":
    unittest.main()
