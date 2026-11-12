import copy
import unittest

from v2010_audio_gold import compare, digest, prepare_rows, validate_rows


class MatchedAudioTests(unittest.TestCase):
    def fixture(self):
        raw = {
            f"train_{i}": {
                "id": f"train_{i}",
                "context": {"installed_apps": {}},
                "history": [{"role": "user", "audio_text": "previous request"}],
                "audio": f"audio/{i}.wav",
                "audio_text": "current request",
                "label": {"must_stay_local": True},
                "final_state": {"must_stay_local": True},
            }
            for i in range(152)
        }
        audio = [
            {k: row[k] for k in ("id", "context", "history", "audio")}
            for row in raw.values()
        ]
        return raw, audio, {"adapter_sha256": {"weights": "a" * 64}, "alpha": 1}

    def test_all_gold_text_changes_without_transferring_current_labels(self):
        raw, audio, spec = self.fixture()
        rows, contract = prepare_rows(audio, raw, spec)
        validate_rows(rows, audio, spec, contract)
        self.assertTrue(all("label" not in row and "final_state" not in row for row in rows))
        self.assertEqual([r["history"] for r in rows], [r["history"] for r in audio])
        self.assertEqual(contract["fit_receipt"], digest(spec))

    def test_different_model_or_missing_duplicate_and_reordered_ids_fail(self):
        raw, audio, spec = self.fixture()
        rows, contract = prepare_rows(audio, raw, spec)
        for changed in (rows[:-1], rows[::-1], [rows[1], *rows[1:]]):
            with self.assertRaises(ValueError):
                validate_rows(changed, audio, spec, contract)
        with self.assertRaises(ValueError):
            validate_rows(rows, audio, {**spec, "alpha": 0.5}, contract)
        for changed in (audio[:-1], [audio[1], *audio[1:]]):
            with self.assertRaises(ValueError):
                prepare_rows(changed, raw, spec)

    def test_semantic_context_and_injected_current_labels_fail_even_if_rehashed(self):
        raw, audio, spec = self.fixture()
        rows, contract = prepare_rows(audio, raw, spec)
        for key, value in (("context", {}), ("history", []), ("label", "forbidden")):
            changed = copy.deepcopy(rows)
            changed[0][key] = value
            with self.assertRaises(ValueError):
                validate_rows(changed, audio, spec, {**contract, "gold_rows_sha256": digest(changed)})
        raw["train_0"]["audio"] = "different.wav"
        with self.assertRaises(ValueError):
            prepare_rows(audio, raw, spec)

    def test_direction_gap_never_changes_training_or_promotion_gates(self):
        panel = {
            "complete": True,
            "expected": 152,
            "execution_errors": 0,
            "score": 29,
            "timeouts": 1,
            "details": [{"id": f"train_{i}"} for i in range(152)],
        }
        result = compare({**panel, "score": 60}, panel)
        self.assertEqual(result["gold_minus_audio_points"], 31)
        self.assertEqual(result["direction"], "eligible_ASR_pilot")
        for key in ("public_candidate", "g1_pass", "g3_recipe_eligible", "promotion"):
            self.assertFalse(result[key])
        self.assertEqual(compare({**panel, "score": 30}, panel)["direction"], "agent_fitting")
        for changed in (
            {**panel, "complete": False},
            {**panel, "score": float("nan")},
            {**panel, "execution_errors": 1},
            {**panel, "details": panel["details"][::-1]},
        ):
            with self.assertRaises(ValueError):
                compare(changed, panel)
