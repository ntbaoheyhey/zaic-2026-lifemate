import copy
import json
import tempfile
import unittest
from pathlib import Path

from r11_augment_entities import (
    build_mapping,
    grounded_entities,
    time_shift_allowed,
    transformer,
)
from r11_rationalize import (
    TrainingToolHint,
    choose_rows,
    digest,
    summarize,
    verify_model,
)


class EntityAugmentationTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "id": "train_x",
            "audio_text": "Thêm 3 quả táo vào danh sách Đi chợ",
            "audio": "train/audio/3.wav",
            "history": [],
            "label": {
                "tool_calls": [
                    {
                        "name": "shopping.add",
                        "arguments": {"name": "táo", "quantity": 3, "list_id": "3"},
                    }
                ]
            },
        }
        self.initial = {
            "_meta": {"tools": ["shopping.add"], "current_time": "2026-11-05T10:00"},
            "shopping": {"name": "Đi chợ", "id": "3", "order": 3},
        }

    def test_aliases_preserve_protocol_ids_audio_and_unrelated_integer_fields(self):
        original = copy.deepcopy(self.row)
        entities, numbers, shift = build_mapping(self.row, self.initial, 0)
        self.assertNotIn("shopping.add", entities)
        change = transformer(entities, numbers, shift)
        row = change(self.row)
        self.assertEqual(self.row, original)
        self.assertEqual(row["audio"], original["audio"])
        self.assertEqual(row["label"]["tool_calls"][0]["name"], "shopping.add")
        self.assertEqual(row["label"]["tool_calls"][0]["arguments"]["list_id"], "3")
        self.assertEqual(row["label"]["tool_calls"][0]["arguments"]["quantity"], 6)
        self.assertIn("6 quả táo An", row["audio_text"])
        self.assertEqual(change(self.initial)["shopping"]["order"], 3)
        self.assertEqual(change(self.initial)["_meta"]["tools"], ["shopping.add"])

    def test_ambiguous_numeric_references_are_not_scaled(self):
        self.row["audio_text"] = "Lúc 3 giờ thêm 3 quả táo"
        self.assertEqual(build_mapping(self.row, self.initial, 0)[1], {})
        self.row["audio_text"] = "Thêm 3 quả táo vào danh sách 3"
        self.assertEqual(build_mapping(self.row, self.initial, 0)[1], {})

    def test_bounded_device_values_and_conditional_requests(self):
        self.row["audio_text"] = "Đặt điều hòa 26 độ và đèn 50 phần trăm"
        self.row["label"]["tool_calls"] = [
            {"name": "set", "arguments": {"temperature": 26, "brightness": 50}}
        ]
        self.assertEqual(build_mapping(self.row, self.initial, 0)[1], {26: 27, 50: 60})
        self.assertEqual(build_mapping(self.row, self.initial, 2)[1], {26: 25, 50: 40})
        self.row["audio_text"] = "Nếu nhiệt độ trên 26 độ thì đặt đèn 50 phần trăm"
        self.assertEqual(build_mapping(self.row, self.initial, 0)[1], {})

    def test_time_shift_is_consistent_and_refuses_day_crossing_or_absolute_anchor(self):
        self.row["audio_text"] = "Nhắc tôi sau 10 phút"
        self.assertTrue(time_shift_allowed(self.row, self.initial, 5))
        change = transformer({}, {}, 5)
        shifted = change({"current_time": "2026-11-05T10:00:00+07:00", "time": "10:10"})
        self.assertEqual(shifted["current_time"], "2026-11-05T10:05:00+07:00")
        self.assertEqual(shifted["time"], "10:15")
        self.initial["_meta"]["current_time"] = "2026-11-05T23:58"
        self.assertFalse(time_shift_allowed(self.row, self.initial, 5))
        self.row["audio_text"] = "Nhắc tôi lúc 10 giờ, sau 10 phút"
        self.assertFalse(time_shift_allowed(self.row, {}, 5))

    def test_overlapping_entity_aliases_are_simultaneous(self):
        change = transformer({"an": "An Bình", "an bình": "An Bình Chi"}, {}, 0)
        self.assertEqual(change("An Bình gặp An"), "An Bình Chi gặp An Bình")

    def test_inferred_title_cannot_be_renamed_from_its_own_result(self):
        baseline = {
            "item": {"request": "Tạo cuộc họp cho nhóm thiết kế", "history": []},
            "steps": [
                {
                    "action": {
                        "name": "video_meeting.create",
                        "arguments": {"title": "Họp nhóm Thiết kế"},
                    },
                    "result": {"title": "Họp nhóm Thiết kế"},
                }
            ],
        }
        mapping = {"họp nhóm thiết kế": "Họp nhóm Thiết kế An"}
        self.assertEqual(grounded_entities(mapping, baseline), ({}, list(mapping)))
        baseline["item"]["request"] = "Tạo Họp nhóm Thiết kế"
        self.assertEqual(grounded_entities(mapping, baseline), (mapping, []))

    def test_read_observation_grounds_only_later_aliases(self):
        baseline = {
            "item": {"request": "Thêm món đã mua lần trước", "history": []},
            "steps": [
                {
                    "action": {"name": "history.read", "arguments": {}},
                    "result": {"name": "Táo"},
                },
                {
                    "action": {"name": "shopping.add", "arguments": {"name": "Táo"}},
                    "result": {},
                },
            ],
        }
        mapping = {"táo": "Táo An"}
        self.assertEqual(grounded_entities(mapping, baseline), (mapping, []))
        baseline["steps"].reverse()
        self.assertEqual(grounded_entities(mapping, baseline), ({}, ["táo"]))

    def test_alias_shadowing_checks_transformed_input_and_rechecks_shorter_match(self):
        baseline = {
            "item": {"request": "Họp cho Thiết kế", "history": []},
            "steps": [
                {"action": {"arguments": {"title": "Họp nhóm Thiết kế"}}, "result": {}}
            ],
        }
        mapping = {
            "họp nhóm thiết kế": "Họp nhóm Thiết kế An",
            "thiết kế": "Thiết kế Bình",
        }
        self.assertEqual(
            grounded_entities(mapping, baseline),
            ({"thiết kế": "Thiết kế Bình"}, ["họp nhóm thiết kế"]),
        )
        baseline["item"]["request"] = "Gặp An Bình"
        baseline["steps"][0]["action"]["arguments"] = {"name": "An"}
        mapping = {"an": "An Dũng", "an bình": "An Bình Chi"}
        self.assertEqual(
            grounded_entities(mapping, baseline), ({"an bình": "An Bình Chi"}, ["an"])
        )


class RationalizationTests(unittest.TestCase):
    def test_model_verifier_rejects_changed_checkpoint_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory)
            names = [
                "model.safetensors",
                "config.json",
                "tokenizer.json",
                "tokenizer_config.json",
            ]
            for name in names:
                (model / name).write_text(name)
            manifest = {
                "conversion": {"output_sha256": {n: digest(model / n) for n in names}}
            }
            (model / "download-manifest.json").write_text(json.dumps(manifest))
            self.assertEqual(len(verify_model(model)["files_sha256"]), 4)
            (model / "model.safetensors").write_text("changed")
            with self.assertRaisesRegex(ValueError, "fingerprint changed"):
                verify_model(model)

    def test_sample_selection_is_deterministic_and_stratified(self):
        rows = [
            {"id": str(i), "label": {"tool_calls": [] if i < 20 else [{"name": "act"}]}}
            for i in range(100)
        ]
        selected, counts = choose_rows(rows)
        reverse, _ = choose_rows(list(reversed(rows)))
        self.assertEqual(selected, reverse)
        self.assertEqual(len(selected), 64)
        self.assertEqual(counts, {"empty": 13, "action": 51})

    def test_oracle_hint_is_bound_to_training_sample_and_never_returns_arguments(self):
        hint = TrainingToolHint(
            {
                "id": "a",
                "label": {
                    "tool_calls": [{"name": "x", "arguments": {"secret": "label"}}]
                },
            }
        )
        self.assertEqual(
            hint.predict_names({}, {}, "oracle-training-only", "a"),
            {"x", "sys.ask_missing_info"},
        )
        with self.assertRaises(ValueError):
            hint.predict_names({}, {}, "clf", "a")
        with self.assertRaises(ValueError):
            hint.predict_names({}, {}, "oracle-training-only", "b")

    def test_new_success_gate_excludes_already_correct_and_invalid_hashes(self):
        records = [
            {
                "id": sid,
                "trial": trial,
                "metrics": {
                    "score_with_recorded_timeouts": int(sid == "good" or trial > 0),
                    "hash_valid": not (sid == "bad" and trial == 4),
                    "schema_rejections": 0,
                },
            }
            for sid in ["good", "bad"]
            for trial in range(5)
        ]
        result = summarize(records, ["good", "bad"])
        self.assertEqual(result["new_correct_rollouts"], 3)
        self.assertEqual(result["new_correct_rollout_fraction"], 3 / 8)
        self.assertEqual(result["rescued_sources"], 1)
        self.assertFalse(result["expand_gate_met"])
        with self.assertRaises(ValueError):
            summarize(records[:-1], ["good", "bad"])
        with self.assertRaises(ValueError):
            summarize([*records, records[0]], ["good", "bad"])


if __name__ == "__main__":
    unittest.main()
