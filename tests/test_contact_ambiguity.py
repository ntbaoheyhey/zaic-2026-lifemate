import copy
import unittest

from test_baseline import FakeEnv
from test_native_agent import NativeBackend, xml

from lifemate.contact_ambiguity import clarify_ambiguous_contact
from lifemate.native_agent import run_agent

CONTACTS = [
    {"id": "person_a", "name": "An", "relation": "neighbor", "phone": "012345"},
    {"id": "person_b", "name": "An", "relation": "colleague", "phone": "067890"},
]
OBSERVATIONS = [
    (
        {"name": "contacts.search", "arguments": {"query": "An"}},
        {"ok": True, "contacts": CONTACTS},
    ),
]
ACTION = {"name": "phone.call", "arguments": {"contact_id": "person_a"}}
ITEM = {
    "request": "Call An",
    "history": [],
    "context": {
        "installed_apps": {
            "contacts": {"tools": ["contacts.search"]},
            "phone": {"tools": ["phone.call"]},
        }
    },
}
CATALOG = {
    "contacts.search": {
        "name": "contacts.search",
        "kind": "read",
        "parameters": {
            "properties": {"query": {"type": "string"}},
        },
    },
    "phone.call": {
        "name": "phone.call",
        "kind": "write",
        "parameters": {
            "properties": {
                "contact_id": {"type": "string", "x-ref": "contacts.contacts"}
            },
        },
    },
    "sys.ask_missing_info": {
        "name": "sys.ask_missing_info",
        "parameters": {
            "properties": {
                "tool_name": {"type": "string"},
                "params": {"type": "array"},
            },
        },
    },
}


class ContactEnv(FakeEnv):
    def call(self, name, args):
        super().call(name, args)
        return {"ok": True, "contacts": copy.deepcopy(CONTACTS)}


class ContactAmbiguityTests(unittest.TestCase):
    def test_duplicate_names_clarify_without_changing_inputs(self):
        before = copy.deepcopy((ACTION, ITEM, OBSERVATIONS))
        call, reason = clarify_ambiguous_contact(ACTION, ITEM, OBSERVATIONS)
        self.assertEqual(
            call,
            {
                "name": "sys.ask_missing_info",
                "arguments": {
                    "tool_name": "phone.call",
                    "params": ["contact_id"],
                },
            },
        )
        self.assertEqual(reason["candidates"], 2)
        self.assertEqual((ACTION, ITEM, OBSERVATIONS), before)

    def test_explicit_distinguishing_cues_abstain(self):
        for cue in ("neighbor", "012345", "person_a"):
            with self.subTest(cue=cue):
                sample = {**ITEM, "request": "Call An " + cue}
                self.assertEqual(
                    clarify_ambiguous_contact(ACTION, sample, OBSERVATIONS),
                    (ACTION, None),
                )

    def test_unique_names_and_duplicate_records_are_not_ambiguous(self):
        for records in (
            [CONTACTS[0]],
            [CONTACTS[0], CONTACTS[0]],
            [CONTACTS[0], {**CONTACTS[1], "name": "Binh"}],
        ):
            obs = [(OBSERVATIONS[0][0], {"ok": True, "contacts": records})]
            self.assertEqual(
                clarify_ambiguous_contact(ACTION, ITEM, obs), (ACTION, None)
            )

    def test_only_successful_current_search_is_used(self):
        for obs in (
            [],
            [({"name": "other.search"}, OBSERVATIONS[0][1])],
            [(OBSERVATIONS[0][0], {"ok": False, "contacts": CONTACTS})],
        ):
            self.assertEqual(
                clarify_ambiguous_contact(ACTION, ITEM, obs), (ACTION, None)
            )

    def test_prior_selected_contact_abstains(self):
        sample = {**ITEM, "history": [{"role": "assistant", "tool_calls": [ACTION]}]}
        self.assertEqual(
            clarify_ambiguous_contact(ACTION, sample, OBSERVATIONS), (ACTION, None)
        )

    def test_hidden_fields_and_assistant_text_do_not_disambiguate(self):
        sample = {
            **ITEM,
            "label": {"relation": "neighbor"},
            "audio_text": "neighbor",
            "final_state": {"phone": "012345"},
            "history": [{"role": "assistant", "text": "neighbor"}],
        }
        self.assertIsNotNone(clarify_ambiguous_contact(ACTION, sample, OBSERVATIONS)[1])

    def test_explicit_phone_or_unrelated_action_is_untouched(self):
        for action in (
            {"name": "phone.call", "arguments": {"phone_number": "012345"}},
            {"name": "contacts.get", "arguments": {"contact_id": "person_a"}},
            {"name": "phone.call", "arguments": {"contact_id": "unknown"}},
        ):
            self.assertEqual(
                clarify_ambiguous_contact(action, ITEM, OBSERVATIONS), (action, None)
            )

    def test_live_execution_clarifies_without_hidden_state_or_extra_generation(self):
        for enabled in (False, True):
            env = ContactEnv()
            backend = NativeBackend(
                [
                    xml("contacts.search", query="An"),
                    xml("phone.call", contact_id="person_a"),
                    "Done",
                ]
            )
            pred, trace = run_agent(
                ITEM, CATALOG, env, backend, contact_ambiguity_guard=enabled
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(
                pred["tool_calls"][-1]["name"],
                "sys.ask_missing_info" if enabled else "phone.call",
            )
            self.assertEqual(
                trace["stop_reason"], "ask_missing_info" if enabled else "final_text"
            )
            self.assertEqual(len(backend.messages), 2 if enabled else 3)


if __name__ == "__main__":
    unittest.main()
