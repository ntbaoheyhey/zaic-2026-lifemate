import collections
import unittest

from l10_dynamic_fewshot import DynamicBank, example_text, terms


class DynamicRetrievalTest(unittest.TestCase):
    def test_retrieval_respects_tools_source_and_ignores_context(self):
        def row(identifier, text, tools):
            return {
                "id": identifier,
                "apps": ["alarm"],
                "tool_names": tools,
                "reference_tokens": 100,
                "messages": [
                    {
                        "role": "user",
                        "content": "Ví dụ train độc lập; báo thức báo thức",
                    },
                    {"role": "user", "content": text},
                    {"role": "tool", "content": "hidden answer báo thức"},
                ],
            }

        bank = object.__new__(DynamicBank)
        bank.examples = [
            row("self", "đặt báo thức", ["alarm.create"]),
            row("forbidden", "đặt báo thức", ["alarm.delete"]),
            row("relevant", "đặt báo thức sáng mai", ["alarm.create"]),
            row("short", "xem dự báo thời tiết", ["alarm.create"]),
        ]
        bank.docs = {
            x["id"]: collections.Counter(terms(example_text(x))) for x in bank.examples
        }
        bank.df = collections.Counter(token for d in bank.docs.values() for token in d)
        bank.avglen = sum(sum(d.values()) for d in bank.docs.values()) / len(bank.docs)
        item = {
            "context": {"installed_apps": {"alarm": {}}},
            "request": "đặt báo thức",
            "history": [],
            "label": {"secret": "must not influence retrieval"},
        }
        found = bank.candidates(item, {"alarm.create"}, "self")
        self.assertEqual([x["id"] for x in found], ["relevant", "short"])
        self.assertNotIn("hidden", bank.docs["relevant"])
        self.assertNotIn("thức", bank.docs["short"])


if __name__ == "__main__":
    unittest.main()
