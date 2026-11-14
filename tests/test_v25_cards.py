import json
import tempfile
import unittest
from pathlib import Path

from v25_build_cards import build, param_text
from v25_card_evidence import train_evidence

from lifemate.tool_cards import apply_tool_cards, schema_sha256


class CardAuthoringTests(unittest.TestCase):
    def test_email_address_is_not_mistaken_for_contact_id(self):
        text = param_text(
            "to", {"type": "array", "description": "lấy từ contacts.search"}, True
        )
        self.assertIn("email", text)
        self.assertNotIn("id từ", text)

    def test_payment_text_uses_only_this_schema_enum(self):
        text = param_text("payment", {"enum": ["cash", "ewallet"]}, False)
        self.assertIn("cash=", text)
        self.assertNotIn("cod=", text)
        self.assertNotIn("bank=", text)
        self.assertLessEqual(len(text), 80)

    def test_omission_guidance_does_not_erase_reference_resolution(self):
        spec = {"type": "string", "x-ref": "contacts.contacts"}
        self.assertEqual(param_text("contact_id", spec, False), "")
        self.assertIn("Bỏ", param_text("limit", {"type": "integer"}, False))

    def test_train_statistics_exclude_dev_wording_and_count_conditional_presence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "train").mkdir()
            spec = {
                "name": "invented.add",
                "parameters": {
                    "properties": {
                        "title": {"type": "string"},
                        "repeat": {"type": "string"},
                    },
                    "required": ["title"],
                },
            }
            (root / "train/train_tools_catalog.json").write_text(
                json.dumps({"apps": [{"tools": [spec]}]})
            )
            rows = [
                {
                    "id": "train_" + str(i),
                    "audio_text": "lặp hằng ngày",
                    "label": {
                        "tool_calls": [
                            {
                                "name": "invented.add",
                                "arguments": {"title": "invented", "repeat": "daily"},
                            }
                        ]
                    },
                }
                for i in range(5)
            ]
            rows.append(
                {
                    "id": "train_dev",
                    "audio_text": "dev_sentinel",
                    "label": {
                        "tool_calls": [
                            {"name": "invented.add", "arguments": {"title": "holdout"}}
                        ]
                    },
                }
            )
            (root / "train/train.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows)
            )
            pins = root / "pins.json"
            pins.write_text(json.dumps({"heldout_panels": {"A152": ["train_dev"]}}))
            evidence = train_evidence(root, pins)
            self.assertEqual(evidence["included_sources"], 5)
            self.assertEqual(evidence["counts"]["invented.add"], 5)
            self.assertNotIn("dev_sentinel", json.dumps(evidence))
            cue = evidence["optional_wording_ge90pct_min5"]["invented.add"]["repeat"][
                "hằng ngày"
            ]
            self.assertEqual(cue, {"occurrences": 5, "present": 5})

    def test_compiler_binds_to_catalog_schema_and_preserves_other_specs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tool = {
                "name": "invented.add",
                "description": "Thêm mục",
                "parameters": {
                    "type": "object",
                    "properties": {"title": {"type": "string"}},
                    "required": ["title"],
                },
            }
            catalog = {"apps": [{"id": "invented", "tools": [tool]}]}
            for split in ["train", "public_test"]:
                (root / split).mkdir()
                (root / split / (split + "_tools_catalog.json")).write_text(
                    json.dumps(catalog)
                )
            cards = build(
                root,
                {"priority_apps": [["invented", 5]], "conventions": {}},
                {"tools": []},
                "full",
            )
            self.assertEqual(len(cards), 1)
            self.assertEqual(
                cards[0]["schema_sha256"], schema_sha256(tool["parameters"])
            )
            specs = [{"type": "function", "function": tool}]
            augmented = apply_tool_cards(specs, cards)
            self.assertIn("Thiếu title", augmented[0]["function"]["description"])
            self.assertEqual(tool["description"], "Thêm mục")
            self.assertEqual(augmented[0]["function"]["parameters"], tool["parameters"])
