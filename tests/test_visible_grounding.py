import copy
import tempfile
import unittest

import test_audio_pipeline
from test_baseline import CATALOG as AUDIO_CATALOG
from test_baseline import FakeEnv, ScriptedBackend
from test_environment_context import CharacterTokenizer
from test_live_argument_repair import CATALOG, ITEM
from test_live_asr_environment_context import Speech
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample
from lifemate.visible_grounding import (
    asr_visible_context,
    input_sources,
    normalize,
    repair_visible_call,
    unique_repair,
)


class VisibleGroundingTests(unittest.TestCase):
    def test_lossy_vietnamese_collisions_and_multiple_close_values_abstain(self):
        self.assertEqual(normalize("  Đặng—VĂN. An "), "dang van an")
        self.assertEqual(
            unique_repair("nguyen an", ["Nguyễn An", "Nguyễn Án"]), "nguyen an"
        )
        self.assertEqual(unique_repair("abcde", ["abcdf", "abcdg"]), "abcde")
        self.assertEqual(
            unique_repair("nguyen van an", ["Nguyễn Văn An"]), "Nguyễn Văn An"
        )
        self.assertEqual(
            unique_repair("nguyen van am", ["Nguyễn Văn An"]), "Nguyễn Văn An"
        )
        self.assertEqual(unique_repair("An", ["Ân", "An"]), "An")

    def test_numeric_time_and_already_grounded_wrong_choice_are_not_guessed(self):
        catalog = {
            "demo.set": {
                "app": "demo",
                "parameters": {
                    "properties": {
                        "amount": {"type": "number"},
                        "time": {"type": "string"},
                        "item_id": {"type": "string", "x-ref": "demo.items"},
                    }
                },
            }
        }
        call = {
            "name": "demo.set",
            "arguments": {"amount": 10, "time": "14:30", "item_id": "item_01"},
        }
        sources = [
            ("demo", {"time": "14:45", "items": [{"id": "item_01"}, {"id": "item_02"}]})
        ]
        self.assertEqual(repair_visible_call(call, catalog, sources), (call, []))

    def test_ungrounded_id_can_use_only_visible_matching_app(self):
        catalog = {
            "contacts.get": {
                "app": "contacts",
                "parameters": {
                    "properties": {
                        "contact_id": {"type": "string", "x-ref": "contacts.contacts"}
                    }
                },
            }
        }
        call = {"name": "contacts.get", "arguments": {"contact_id": "contact_0l"}}
        self.assertEqual(
            repair_visible_call(call, catalog, [("email", {"id": "contact_01"})]),
            (call, []),
        )
        repaired, log = repair_visible_call(
            call, catalog, [("contacts", {"id": "contact_01"})]
        )
        self.assertEqual(repaired["arguments"]["contact_id"], "contact_01")
        self.assertEqual(len(log), 1)
        self.assertEqual(call["arguments"]["contact_id"], "contact_0l")

    def test_live_calls_use_repaired_value_and_never_read_hidden_state(self):
        item = copy.deepcopy(ITEM)
        item["history"] = [
            {
                "role": "assistant",
                "tool_calls": [{"name": "contacts.search", "arguments": {}}],
                "tool_results": [{"contacts": [{"name": "Nguyễn Văn An"}]}],
            }
        ]
        env = FakeEnv()
        pred, trace = run_agent(
            item,
            CATALOG,
            env,
            NativeBackend([xml("contacts.search", query="nguyen van an"), "Finished."]),
            visible_grounding=True,
        )
        self.assertEqual(pred["tool_calls"], env.get_tool_calls())
        self.assertEqual(pred["tool_calls"][0]["arguments"]["query"], "Nguyễn Văn An")
        self.assertEqual(len(trace["trace"][0]["visible_grounding_repairs"]), 1)
        pred2, _ = run_agent(
            ITEM,
            CATALOG,
            FakeEnv(),
            NativeBackend([xml("contacts.search", query="nguyen van an"), "Finished."]),
            visible_grounding=True,
        )
        self.assertEqual(pred2["tool_calls"][0]["arguments"]["query"], "nguyen van an")

    def test_asr_hints_ignore_gold_hidden_apps_and_current_user_transcript(self):
        row = copy.deepcopy(ITEM)
        row.update(
            audio_text="SECRET_GOLD",
            label={"name": "SECRET_LABEL"},
            final_state={"name": "SECRET_FINAL"},
        )
        row["context"].update(
            user_profile={"name": "Visible Name"}, hidden_env={"name": "SECRET_ENV"}
        )
        row["context"]["installed_apps"]["contacts"]["state"] = {"name": "SECRET_APP"}
        row["history"] = [
            {"role": "user", "text": "SECRET_TEXT", "audio_text": "SECRET_HISTORY"}
        ]
        context = asr_visible_context(row, CATALOG, CharacterTokenizer())
        self.assertEqual(context, "Visible Name")
        self.assertNotIn("SECRET", str(input_sources(row)))

    def test_visible_asr_reaches_real_pipeline_without_state_reads(self):
        fixture = test_audio_pipeline.AudioTests()
        row = fixture.row()
        row["context"]["user_profile"] = {"name": "Visible Name"}
        speech = Speech()
        with tempfile.TemporaryDirectory() as root:
            fixture.make_files(root)
            pred, trace, _ = run_sample(
                row,
                "train",
                root,
                AUDIO_CATALOG,
                FakeEnv(),
                ScriptedBackend(['{"done":true}']),
                asr=speech,
                asr_context_visible=True,
            )
        self.assertEqual(speech.contexts, ["Visible Name", "Visible Name"])
        self.assertLessEqual(trace["asr_visible_context"]["tokens"], 200)
        self.assertFalse(trace["execution_error"])
        self.assertIn("state_hash", pred)


if __name__ == "__main__":
    unittest.main()
