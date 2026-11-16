import copy
import json
import tempfile
import time
import unittest
from pathlib import Path

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.fewshot import FewShotBackend, FewShotBank, digest
from lifemate.native_agent import build_messages, run_agent


class Tokenizer:
    chat_template = "<function=synthetic><parameter=value>"

    def apply_chat_template(self, messages, **kwargs):
        return [0] * (len(json.dumps(messages, ensure_ascii=False)) // 4 + 1)


class FewShotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.original = self.root / "splits.json"
        self.original.write_text(
            json.dumps(
                {
                    "dataset_sha256": "data",
                    "partitions": {
                        "train": ["a", "b", "c", "current", "other"],
                        "dev": ["dev"],
                    },
                }
            )
        )
        self.examples = []
        for source in ["a", "b", "c", "current", "other"]:
            self.examples.append(
                {
                    "id": source,
                    "apps": ["unrelated"]
                    if source == "other"
                    else list(item()["context"]["installed_apps"]),
                    "tool_names": ["light.list"],
                    "messages": [
                        {"role": "user", "content": "Synthetic training example"},
                        {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call0",
                                    "type": "function",
                                    "function": {"name": "light.list", "arguments": {}},
                                }
                            ],
                        },
                        {
                            "role": "tool",
                            "name": "light.list",
                            "tool_call_id": "call0",
                            "content": '{"ok":true}',
                        },
                        {"role": "assistant", "content": ""},
                    ],
                    "actual_calls": 1,
                    "reference_tokens": 100,
                }
            )
        self.write_bank()

    def write_bank(self):
        data = self.root / "examples.jsonl"
        data.write_text("".join(json.dumps(row) + "\n" for row in self.examples))
        (self.root / "manifest.json").write_text(
            json.dumps(
                {
                    "original_manifest_sha256": digest(self.original),
                    "dataset_sha256": "data",
                    "examples_sha256": digest(data),
                    "allowed_source_ids": ["a", "b", "c", "current", "other"],
                }
            )
        )

    def backend(self, replies=None):
        backend = NativeBackend(replies or [""])
        backend.tokenizer = Tokenizer()
        backend.context_limit = 16384
        return backend

    def test_bank_rejects_heldout_and_changed_data_even_with_recomputed_data_hash(self):
        bank = FewShotBank(self.root, self.original)
        self.assertEqual(len(bank.examples), 5)
        (self.root / "examples.jsonl").write_text("changed")
        with self.assertRaises(ValueError):
            FewShotBank(self.root, self.original)
        self.examples[0]["id"] = "dev"
        self.write_bank()
        with self.assertRaises(ValueError):
            FewShotBank(self.root, self.original)

    def test_bank_rejects_escalated_roles_and_incorrect_tool_metadata(self):
        self.examples[0]["messages"][0]["role"] = "system"
        self.write_bank()
        with self.assertRaises(ValueError):
            FewShotBank(self.root, self.original)
        self.examples[0]["messages"][0]["role"] = "user"
        self.examples[0]["tool_names"] = []
        self.write_bank()
        with self.assertRaises(ValueError):
            FewShotBank(self.root, self.original)

    def test_selection_preserves_current_input_and_uses_only_matching_train_tools(self):
        bank = FewShotBank(self.root, self.original)
        backend = self.backend()
        wrapper = FewShotBackend(
            backend, bank, item(), source_id="current", token_budget=2048
        )
        messages = build_messages(item())
        before = copy.deepcopy(messages)
        tools = [{"function": {"name": "light.list"}}]
        wrapper.complete(
            messages, max_tokens=256, deadline=time.monotonic() + 10, tools=tools
        )
        self.assertEqual(messages, before)
        self.assertEqual(wrapper.turns[0]["source_ids"], ["a", "b", "c"])
        sent = backend.messages[0]
        self.assertEqual(sent[0], before[0])
        self.assertEqual(sent[-len(before[1:]) :], before[1:])
        call_ids = [c["id"] for m in sent for c in m.get("tool_calls", [])]
        self.assertEqual(len(call_ids), len(set(call_ids)))
        self.assertLessEqual(wrapper.turns[0]["additional_tokens"], 2048)
        self.assertLessEqual(
            wrapper.turns[0]["prompt_tokens"] + 256, backend.context_limit
        )
        self.assertEqual(
            bank.examples[0]["messages"][1]["tool_calls"][0]["id"], "call0"
        )

    def test_tight_budget_omits_whole_examples_and_never_injects_only_one(self):
        bank = FewShotBank(self.root, self.original)
        backend = self.backend()
        messages = build_messages(item())
        wrapper = FewShotBackend(
            backend, bank, item(), source_id="current", token_budget=1
        )
        wrapper.complete(
            messages,
            max_tokens=256,
            deadline=time.monotonic() + 10,
            tools=[{"function": {"name": "light.list"}}],
        )
        self.assertEqual(wrapper.turns[0]["examples"], 0)
        self.assertEqual(backend.messages[0], messages)

    def test_tokenizer_mapping_counts_tokens_not_mapping_fields(self):
        class MappingTokenizer:
            def apply_chat_template(self, messages, **kwargs):
                return {"input_ids": [0] * 100, "attention_mask": [1] * 100}

        backend = self.backend()
        backend.tokenizer = MappingTokenizer()
        wrapper = FewShotBackend(
            backend, FewShotBank(self.root, self.original), item(), source_id="current"
        )
        self.assertEqual(wrapper.token_count(build_messages(item()), []), 100)

    def test_demonstration_calls_are_not_executed_in_the_sample_environment(self):
        bank = FewShotBank(self.root, self.original)
        backend = self.backend([xml("light.list"), "Đã xong"])
        wrapper = FewShotBackend(
            backend, bank, item(), source_id="current", token_budget=2048
        )
        env = FakeEnv()
        prediction, trace = run_agent(item(), CATALOG, env, wrapper)
        self.assertEqual(len(prediction["tool_calls"]), 1)
        self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
        self.assertEqual(prediction["tool_calls"][0]["name"], "light.list")
        self.assertEqual(wrapper.turns[0]["examples"], 3)
        self.assertEqual(trace["executed_call_count"], 1)


if __name__ == "__main__":
    unittest.main()
