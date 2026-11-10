import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from v20_prepare_g3 import gold_rows, load_pinned_rows, save, top_up_masking


def row(sid):
    return {
        "id": sid,
        "kind": "gold",
        "function_masked": False,
        "messages": [
            {"role": "user", "content": "Create a note."},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "type": "function",
                        "id": "call_0_0",
                        "function": {
                            "name": "notes.create",
                            "arguments": {"content": "Unchanged"},
                        },
                    }
                ],
            },
            {"role": "tool", "name": "notes.create", "content": '{"ok":true}'},
            {"role": "assistant", "content": ""},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "notes.create",
                    "description": "Create a note",
                    "parameters": {
                        "type": "object",
                        "properties": {"content": {"type": "string"}},
                        "required": ["content"],
                    },
                },
            }
        ],
    }


class G3PreparationTests(unittest.TestCase):
    def test_cached_gold_is_preserved_and_only_missing_sources_replay(self):
        cached = row("a")
        raw = {"a": {"id": "a"}, "b": {"id": "b"}}
        catalog, factory = {}, Mock()
        fresh = row("b")
        with (
            patch("v20_prepare_g3.replay", return_value="trajectory") as replay,
            patch(
                "v20_prepare_g3.whole_messages",
                return_value=(fresh["messages"], fresh["tools"], 1),
            ),
        ):
            rows, replayed = gold_rows(raw, [cached], catalog, factory)
        replay.assert_called_once_with(raw["b"], catalog, factory)
        self.assertEqual(replayed, ["b"])
        self.assertEqual(rows[0], cached)
        rows[0]["messages"][0]["content"] = "Changed copy"
        self.assertEqual(cached["messages"][0]["content"], "Create a note.")
        with self.assertRaisesRegex(ValueError, "not a train source"):
            gold_rows({"b": raw["b"]}, [cached], catalog, factory)

    def test_masks_top_up_without_double_renaming_or_changing_values(self):
        rows = [row(str(i)) for i in range(10)]
        self.assertEqual(top_up_masking(rows), {"preserved": 0, "new": 3, "total": 3})
        preserved = {r["id"]: copy.deepcopy(r) for r in rows if r["function_masked"]}
        rows += [row(str(i)) for i in range(10, 20)]
        self.assertEqual(top_up_masking(rows), {"preserved": 3, "new": 3, "total": 6})
        for current in rows:
            if current["id"] in preserved:
                self.assertEqual(current, preserved[current["id"]])
            call = current["messages"][1]["tool_calls"][0]["function"]
            self.assertEqual(list(call["arguments"].values()), ["Unchanged"])
        before = copy.deepcopy(rows)
        self.assertEqual(top_up_masking(rows)["new"], 0)
        self.assertEqual(rows, before)

    def test_local_cache_rejects_modified_rows_and_never_authorizes_training(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cache"
            manifest = save(path, [row("a")], {})
            self.assertFalse(manifest["g1_eligible"])
            self.assertFalse(manifest["g3_frozen"])
            self.assertFalse(manifest["launch_authorized"])
            self.assertEqual(load_pinned_rows(path)[0], [row("a")])
            with self.assertRaises(FileExistsError):
                save(path, [], {})
            with (path / "messages.jsonl").open("a") as stream:
                stream.write(json.dumps(row("b")) + "\n")
            with self.assertRaisesRegex(ValueError, "hash differs"):
                load_pinned_rows(path)


if __name__ == "__main__":
    unittest.main()
