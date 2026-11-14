import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend

from lifemate.native_agent import run_agent
from lifemate.prompt_render import assert_render_parity, render_chat, render_pair
from lifemate.tool_cards import (
    apply_tool_cards,
    cards_for_row,
    fit_tool_cards,
    load_tool_cards,
    schema_sha256,
)


class Tokenizer:
    def encode(self, text, **kwargs):
        return list(text.encode("utf-8"))

    def apply_chat_template(
        self, messages, *, tools=None, add_generation_prompt=True, **kwargs
    ):
        text = json.dumps(tools, ensure_ascii=False) + "\n"
        for message in messages:
            text += message["role"] + ":" + message.get("content", "") + "\n"
        return text + ("assistant:" if add_generation_prompt else "")


def card_for(tool, text="Dùng đúng mục đã chọn."):
    f = tool["function"]
    return {
        "tool": f["name"],
        "schema_sha256": schema_sha256(f["parameters"]),
        "text": text,
        "params": {},
        "sources": ["invented unit-test schema"],
    }


class ToolCardsTests(unittest.TestCase):
    def test_run_spec_preserves_the_pinned_option_and_rejects_unpinned_cards(self):
        from submission_entrypoint import runtime_config

        option = {"path": "cards-v1.json", "sha256": "a" * 64}
        self.assertNotIn("tool_cards", runtime_config({}))
        self.assertEqual(runtime_config({"tool_cards": option})["tool_cards"], option)
        for invalid in (
            "cards.json",
            {"path": "cards.json"},
            {"path": "", "sha256": "a" * 64},
            {"path": "cards.json", "sha256": "invalid"},
        ):
            with self.assertRaises(ValueError):
                runtime_config({"tool_cards": invalid})
        with self.assertRaises(ValueError):
            runtime_config({"controller": "baseline", "tool_cards": option})

    def setUp(self):
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": "Mô tả gốc",
                    "returns": "items[]",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string", "x-ref": "invented.items"}
                        },
                        "required": ["id"],
                    },
                },
            }
            for name in ["invented.a", "invented.b"]
        ]
        self.cards = [card_for(t) for t in self.tools]

    def test_off_is_identity_and_matching_additions_never_mutate_inputs(self):
        before = copy.deepcopy(self.tools)
        self.assertIs(apply_tool_cards(self.tools, None), self.tools)
        self.cards[0]["params"] = {"id": "Lấy ID từ kết quả đọc đã thấy."}
        out = apply_tool_cards(self.tools, self.cards)
        self.assertEqual(self.tools, before)
        f = out[0]["function"]
        self.assertEqual(f["returns"], "items[]")
        self.assertEqual(f["parameters"]["required"], ["id"])
        self.assertEqual(f["parameters"]["properties"]["id"]["x-ref"], "invented.items")
        self.assertEqual(f["description"], "Mô tả gốc\nDùng đúng mục đã chọn.")
        self.assertIn("description", f["parameters"]["properties"]["id"])

    def test_unknown_name_or_changed_schema_is_exact_fallback(self):
        for change in ["name", "parameters"]:
            tools = copy.deepcopy(self.tools)
            if change == "name":
                tools[0]["function"]["name"] = "unseen.new_tool"
            else:
                tools[0]["function"]["parameters"]["required"] = []
            self.assertEqual(apply_tool_cards(tools, self.cards)[0], tools[0])
        schema = self.tools[0]["function"]["parameters"]
        self.assertEqual(
            schema_sha256(schema), schema_sha256(dict(reversed(list(schema.items()))))
        )

    def test_pinned_file_tamper_and_duplicate_cards_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cards.json"
            path.write_text(json.dumps(self.cards))
            option = {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            self.assertEqual(load_tool_cards(option), self.cards)
            path.write_text(path.read_text() + " ")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                load_tool_cards(option)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            apply_tool_cards(self.tools, self.cards + self.cards[:1])

    def test_absent_file_preserves_original_prompt_and_tools(self):
        with tempfile.TemporaryDirectory() as folder:
            option = {"path": str(Path(folder) / "absent.json"), "sha256": "0" * 64}
            self.assertIsNone(load_tool_cards(option))
            before, after = NativeBackend(["Done"]), NativeBackend(["Done"])
            run_agent(item(), CATALOG, FakeEnv(), before)
            run_agent(item(), CATALOG, FakeEnv(), after, tool_cards=option)
            self.assertEqual(before.messages, after.messages)
            self.assertEqual(before.tools, after.tools)
            target = {"role": "assistant", "content": "Done"}
            control = render_pair(
                before.messages[0], target, before.tools[0], Tokenizer()
            )
            absent = render_pair(
                after.messages[0],
                target,
                after.tools[0],
                Tokenizer(),
                tool_cards=option,
            )
            assert_render_parity(control, absent)

    def test_overflow_removes_largest_card_first_with_generation_reserve(self):
        self.cards[0]["text"] = "x" * 300
        self.cards[1]["text"] = "y" * 30
        tools = apply_tool_cards(self.tools, self.cards)
        messages = [{"role": "user", "content": "Giữ nguyên toàn bộ yêu cầu."}]
        tokenizer = Tokenizer()
        only_small = [self.tools[0], tools[1]]
        budget = (
            len(tokenizer.encode(render_chat(tokenizer, messages, tools=only_small)))
            + 256
        )
        result = fit_tool_cards(
            tools, tokenizer, messages, context_limit=budget, reserve_tokens=256
        )
        self.assertEqual(result, only_small)
        self.assertNotEqual(tools[0], self.tools[0])
        self.assertEqual(
            fit_tool_cards(tools, tokenizer, messages, context_limit=10), self.tools
        )

    def test_dropout_is_stable_per_row_and_independent_of_input_order(self):
        chosen = cards_for_row(self.cards, "invented-row", dropout=0.3, seed=2026)
        self.assertEqual(
            chosen, cards_for_row(self.cards, "invented-row", dropout=0.3, seed=2026)
        )
        self.assertEqual(
            chosen,
            list(
                reversed(
                    cards_for_row(
                        list(reversed(self.cards)),
                        "invented-row",
                        dropout=0.3,
                        seed=2026,
                    )
                )
            ),
        )
        self.assertEqual(cards_for_row(self.cards, "row", dropout=1), [])
        with self.assertRaises(ValueError):
            cards_for_row(self.cards, "", dropout=0.3)

    def test_controller_and_pair_share_the_augmented_prefix(self):
        backend = NativeBackend(["Done"])
        run_agent(item(), CATALOG, FakeEnv(), backend)
        cards = [card_for(t) for t in backend.tools[0]]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cards.json"
            path.write_text(json.dumps(cards))
            option = {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            with_cards = NativeBackend(["Done"])
            run_agent(item(), CATALOG, FakeEnv(), with_cards, tool_cards=option)
            pair = render_pair(
                backend.messages[0],
                {"role": "assistant", "content": "Done"},
                backend.tools[0],
                Tokenizer(),
                tool_cards=option,
            )
            actual = render_chat(
                Tokenizer(), with_cards.messages[0], tools=with_cards.tools[0]
            )
            self.assertEqual(pair["prompt"].encode(), actual.encode())

    @unittest.skipUnless(
        os.environ.get("LIFEMATE_DATA_ROOT"), "Local train kit required"
    )
    def test_none_matches_742a8687_on_50_train_samples(self):
        from transformers import AutoTokenizer

        from lifemate.data import make_input, read_jsonl, tools_from_catalog

        root = Path(__file__).resolve().parents[1]
        tokenizer_path = Path(
            os.environ.get(
                "LIFEMATE_TOKENIZER_DIR", root / "data/tool_cards/tokenizer-native"
            )
        )
        if not tokenizer_path.exists():
            self.skipTest("Pinned native Qwen tokenizer required")
        tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
        contract = json.loads((root / "outputs/handoff/v22/A2B.json").read_text())
        self.assertEqual(
            hashlib.sha256(tokenizer.chat_template.encode()).hexdigest(),
            contract["inference_contract"]["prompt_renderer"]["chat_template_sha256"],
        )
        data = Path(os.environ["LIFEMATE_DATA_ROOT"])
        catalog = tools_from_catalog(data, "train")
        pins = json.loads((root / "outputs/handoff/v22/datasets.json").read_text())
        excluded = set(pins["heldout_panels"]["A152"])
        rows = [
            r for r in read_jsonl(data / "train/train.jsonl") if r["id"] not in excluded
        ][:50]
        self.assertEqual(len(rows), 50)
        with tempfile.TemporaryDirectory() as folder:
            modules = []
            for filename in ["native_agent", "prompt_render"]:
                path = Path(folder) / (filename + ".py")
                path.write_bytes(
                    subprocess.check_output(
                        ["git", "show", "742a8687:src/lifemate/" + filename + ".py"],
                        cwd=root,
                    )
                )
                spec = importlib.util.spec_from_file_location(
                    "lifemate._frozen_" + filename, path
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                modules.append(module)
            frozen_agent, frozen_render = modules
            options = {
                "partial_capability_prompt": True,
                "contact_ambiguity_guard": True,
                "block_repeated_calls": True,
                "min_generation_seconds": 3.0,
            }
            for row in rows:
                request = make_input(row, "train")
                before, after = NativeBackend(["Done"]), NativeBackend(["Done"])
                frozen_agent.run_agent(request, catalog, FakeEnv(), before, **options)
                run_agent(
                    request, catalog, FakeEnv(), after, tool_cards=None, **options
                )
                self.assertEqual(before.messages, after.messages)
                self.assertEqual(before.tools, after.tools)
                target = {"role": "assistant", "content": "Done"}
                expected = frozen_render.render_pair(
                    before.messages[0], target, before.tools[0], tokenizer
                )
                actual = render_pair(
                    after.messages[0],
                    target,
                    after.tools[0],
                    tokenizer,
                    tool_cards=None,
                )
                assert_render_parity(expected, actual)
