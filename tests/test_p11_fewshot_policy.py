import collections
import time
import unittest

from l10_dynamic_fewshot import example_text, terms
from p11_fewshot_policy import PolicyBackend, PolicyBank, choose_threshold


def bank_fixture(policy="quota"):
    bank = object.__new__(PolicyBank)
    bank.policy, bank.empty_threshold = policy, None
    bank.pin = {}
    bank.examples = [
        {
            "id": name,
            "apps": ["alarm"],
            "tool_names": ["alarm.create"] if calls else [],
            "actual_calls": calls,
            "reference_tokens": cost,
            "messages": [{"role": "user", "content": text}],
        }
        for name, text, calls, cost in [
            ("empty1", "báo thức", 0, 100),
            ("empty2", "báo thức", 0, 101),
            ("call1", "tạo báo thức", 1, 102),
            ("call2", "đặt báo thức sáng mai", 1, 103),
        ]
    ]
    bank.docs = {
        x["id"]: collections.Counter(terms(example_text(x))) for x in bank.examples
    }
    bank.df = collections.Counter(token for d in bank.docs.values() for token in d)
    bank.avglen = sum(sum(x.values()) for x in bank.docs.values()) / len(bank.docs)
    return bank


ITEM = {
    "context": {"installed_apps": {"alarm": {"tools": ["alarm.create"]}}},
    "request": "báo thức",
    "history": [],
}


class FakeBackend:
    context_limit = 10000

    def __init__(self):
        self.tokenizer = self

    def apply_chat_template(self, messages, **kwargs):
        return [0] * sum(len(m.get("content", "")) for m in messages)

    def complete(self, messages, **kwargs):
        return messages


class PolicyTests(unittest.TestCase):
    def test_quota_survives_token_fit_skipping_and_excludes_self(self):
        bank = bank_fixture()
        ranked = bank.candidates(ITEM, {"alarm.create"}, "call2")
        self.assertEqual(sum(not x["actual_calls"] for x in ranked), 1)
        self.assertNotIn("call2", [x["id"] for x in ranked])
        backend = PolicyBackend(
            FakeBackend(), bank, ITEM, source_id="self", token_budget=300
        )
        backend.complete(
            [{"role": "system", "content": "context"}],
            10,
            time.monotonic() + 10,
            tools=[{"function": {"name": "alarm.create"}}],
        )
        self.assertGreaterEqual(len(backend.selected), 2)
        self.assertLessEqual(sum(not x["actual_calls"] for x in backend.selected), 1)

    def test_confident_empty_exception_is_only_for_nearest_empty(self):
        bank = bank_fixture()
        bank.empty_threshold = 0.0001
        ranked = bank.candidates(ITEM, {"alarm.create"}, "self")
        self.assertFalse(ranked[0]["actual_calls"])
        self.assertEqual(sum(not x["actual_calls"] for x in ranked), 2)
        bank.empty_threshold = 100000
        self.assertEqual(
            sum(
                not x["actual_calls"]
                for x in bank.candidates(ITEM, {"alarm.create"}, "self")
            ),
            1,
        )

    def test_anchor_is_kept_when_later_turn_drops_last_demo(self):
        bank = bank_fixture("anchor")
        backend = PolicyBackend(
            FakeBackend(), bank, ITEM, source_id="self", token_budget=300
        )
        messages = [{"role": "system", "content": "context"}]
        backend.complete(messages, 10, time.monotonic() + 10)
        self.assertEqual(backend.selected[0]["id"], "empty1")
        selected_ids = backend.statistics()["turns"][-1]["source_ids"]
        self.assertGreaterEqual(len(selected_ids), 2)
        backend.backend.context_limit = (
            backend.token_count(inject_for_test(messages, backend.selected[:2]), None)
            + 10
        )
        backend.complete(messages, 10, time.monotonic() + 10)
        self.assertEqual(
            backend.statistics()["turns"][-1]["source_ids"], selected_ids[:2]
        )

    def test_small_or_imprecise_holdout_never_enables_empty_exception(self):
        rows = [
            {"nearest_empty": True, "score": i + 1, "gold_empty": True}
            for i in range(4)
        ]
        self.assertIsNone(choose_threshold(rows)["threshold"])
        rows += [{"nearest_empty": True, "score": 5, "gold_empty": False}]
        self.assertIsNone(choose_threshold(rows)["threshold"])
        rows[-1]["gold_empty"] = True
        self.assertEqual(
            choose_threshold(rows), {"threshold": 1, "support": 5, "precision": 1.0}
        )


def inject_for_test(messages, examples):
    from lifemate.fewshot import inject

    return inject(messages, examples)
