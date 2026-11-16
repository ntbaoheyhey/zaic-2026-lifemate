import copy
import unittest

from v26_g1_errors import align, extract, train_clips, validate_crossfit


class G1ErrorsTest(unittest.TestCase):
    def test_alignment_preserves_separated_errors_and_empty_sides(self):
        spans = align(["a", "b", "c", "d"], ["a", "x", "c", "y", "d"])
        self.assertEqual([s["operation"] for s in spans], ["substitution", "insertion"])
        self.assertEqual(spans[1]["gold_tokens"], [3, 3])
        self.assertEqual(align(["a"], [])[0]["operation"], "deletion")
        self.assertEqual(align([], ["a"])[0]["asr_tokens"], [0, 1])

    def test_entity_and_meaning_errors_keep_original_character_spans(self):
        calls = [{"name": "contacts.search", "arguments": {"query": "Bác Lan"}}]
        errors, cer = extract(
            "Gọi Bác Lan, nếu rảnh.", "Gọi Bác Lâm, không rảnh.", calls
        )
        self.assertGreater(cer, 0)
        self.assertEqual(errors[0]["gold_span"], "Lan")
        self.assertEqual(errors[0]["asr_span"], "Lâm")
        self.assertEqual(errors[0]["class"], "entity_errors")
        self.assertEqual(errors[0]["argument_matches"][0]["field"], "query")
        self.assertEqual(errors[1]["class"], "meaning_errors")

    def test_insertion_inside_name_is_entity(self):
        errors, _ = extract(
            "tìm An Bình",
            "tìm An Văn Bình",
            [{"name": "contacts.search", "arguments": {"query": "An Bình"}}],
        )
        self.assertEqual(errors[0]["gold_span"], "")
        self.assertEqual(errors[0]["asr_span"], "Văn")
        self.assertEqual(errors[0]["class"], "entity_errors")

    def test_case_punctuation_and_number_format_do_not_change_meaning(self):
        self.assertEqual(extract("Xin CHÀO!", "xin chào", [])[0], [])
        errors, _ = extract("lấy 1 món", "lấy một món", [])
        self.assertTrue(errors[0]["number_format_equivalent"])
        self.assertEqual(errors[0]["class"], "other_errors")
        self.assertIn(
            "meaning_errors", extract("mua hai", "mua ba", [])[0][0]["classes"]
        )

    def fixtures(self):
        raw = [
            {
                "id": f"train_{i:04d}",
                "audio": f"audio/train_{i:04d}/current.wav",
                "audio_text": "xin chào",
                "history": [],
                "label": {"tool_calls": []},
            }
            for i in (1, 2)
        ]
        clips = train_clips(raw)
        transcripts = [
            {
                "clip": row["audio"],
                "source_id": row["id"],
                "fold": i,
                "text": "xin chào",
            }
            for i, row in enumerate(raw)
        ]
        pin = {
            "status": "READY",
            "source_disjoint": True,
            "fixed_epoch_without_fold_selection": True,
            "transcripts_sha256": "pinned",
        }
        return raw, clips, transcripts, pin

    def test_complete_source_disjoint_crossfit(self):
        _, clips, rows, pin = self.fixtures()
        validate_crossfit(rows, clips, pin, "pinned")

    def test_rejects_test_sample_and_nontrain_clip(self):
        raw, _, _, _ = self.fixtures()
        raw[0]["id"] = "public_test_0001"
        with self.assertRaisesRegex(ValueError, "labelled train"):
            train_clips(raw)
        raw, _, _, _ = self.fixtures()
        raw[0]["audio"] = "audio/public_test_0001/current.wav"
        with self.assertRaisesRegex(ValueError, "non-train"):
            train_clips(raw)

    def test_rejects_changed_pin_missing_clip_and_wrong_source(self):
        _, clips, rows, pin = self.fixtures()
        for records, digest in [(rows, "changed"), (rows[:-1], "pinned")]:
            with self.assertRaises(ValueError):
                validate_crossfit(records, clips, pin, digest)
        changed = copy.deepcopy(rows)
        changed[0]["source_id"] = "train_9999"
        with self.assertRaisesRegex(ValueError, "source or fold"):
            validate_crossfit(changed, clips, pin, "pinned")

    def test_rejects_source_split_across_folds(self):
        raw, _, _, pin = self.fixtures()
        raw[0]["history"] = [
            {
                "role": "user",
                "audio": "audio/train_0001/history.wav",
                "audio_text": "cũ",
            }
        ]
        clips = train_clips(raw)
        rows = [
            {"clip": clip, "source_id": source[0]["id"], "fold": i % 2, "text": "mới"}
            for i, (clip, source) in enumerate(clips.items())
        ]
        with self.assertRaisesRegex(ValueError, "crosses"):
            validate_crossfit(rows, clips, pin, "pinned")


if __name__ == "__main__":
    unittest.main()
