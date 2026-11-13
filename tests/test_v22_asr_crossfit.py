import copy
import unittest

from v22_asr_crossfit import source_digest, verify
from v22_asr_manifest import source_fold
from v22_asr_train import (
    QWEN_PRETRAINED_NATIVE_SHA256,
    evaluation_epoch,
    require_crossfit_base,
    select_records,
)


def fixture(candidate="W-PM"):
    rows = [
        {
            "clip": f"clip-{i}",
            "source_id": f"train_{i}",
            "turn": "current",
            "fold": source_fold(f"train_{i}"),
            "sha256": f"audio-{i}",
            "text": "abcd",
        }
        for i in range(12)
    ]
    folds = {}
    for fold in (0, 1):
        train, test = select_records(rows, "crossfit", fold)
        identity = {
            "candidate": candidate,
            "repo": "released-base",
            "revision": "pinned-revision",
            "mode": "crossfit",
            "fold": fold,
            "epochs": 2,
            "learning_rate": 2e-5,
            "initial_weights_sha256": (
                QWEN_PRETRAINED_NATIVE_SHA256 if candidate in {"Q-X", "ASR2"} else None
            ),
            "manifest_sha256": "manifest",
            "train_clips": len(train),
            "dev_clips": len(test),
            "train_sources_sha256": source_digest(train),
            "evaluation_sources_sha256": source_digest(test),
        }
        complete = {"epochs": 2, "smoke_passed": True}
        transcripts = [{**r, "text": "abce", "elapsed_seconds": 0.3} for r in test]
        folds[fold] = (identity, complete, transcripts)
    return rows, folds


class CrossfitTests(unittest.TestCase):
    def test_complete_unseen_folds_are_ordered_and_scored(self):
        rows, folds = fixture()
        ordered, receipt = verify(rows, "manifest", folds, 0.3)
        self.assertEqual([r["clip"] for r in ordered], [r["clip"] for r in rows])
        self.assertEqual(receipt["cer"], 0.25)
        self.assertEqual(receipt["clips"], 12)
        self.assertTrue(receipt["source_disjoint"])
        self.assertEqual(set(ordered[0]), {"clip", "source_id", "turn", "text", "fold"})

    def test_source_contamination_and_changed_audio_are_rejected(self):
        rows, folds = fixture()
        folds[0][0]["train_sources_sha256"] = folds[0][0]["evaluation_sources_sha256"]
        with self.assertRaisesRegex(ValueError, "source isolation"):
            verify(rows, "manifest", folds, 0.3)
        rows, folds = fixture()
        left = next(r for r in rows if r["fold"] == 0)
        right = next(r for r in rows if r["fold"] == 1)
        left["sha256"] = right["sha256"]
        with self.assertRaisesRegex(ValueError, "overlap"):
            verify(rows, "manifest", folds, 0.3)

    def test_incomplete_duplicate_and_misassigned_transcripts_are_rejected(self):
        rows, original = fixture()
        for mutation in ("missing", "duplicate", "wrong_source", "wrong_fold"):
            with self.subTest(mutation=mutation):
                folds = copy.deepcopy(original)
                transcripts = folds[0][2]
                if mutation == "missing":
                    transcripts.pop()
                elif mutation == "duplicate":
                    transcripts.append(dict(transcripts[0]))
                elif mutation == "wrong_source":
                    transcripts[0]["source_id"] = "train_unseen"
                else:
                    transcripts[0]["fold"] = 1
                with self.assertRaises(ValueError):
                    verify(rows, "manifest", folds, 0.3)

    def test_each_fold_must_finish_the_same_fixed_epoch(self):
        rows, original = fixture()
        folds = copy.deepcopy(original)
        folds[0][1]["epochs"] = 1
        with self.assertRaisesRegex(ValueError, "completion"):
            verify(rows, "manifest", folds, 0.3)
        folds = copy.deepcopy(original)
        folds[0][0]["epochs"] = folds[0][1]["epochs"] = 1
        with self.assertRaisesRegex(ValueError, "different fixed recipes"):
            verify(rows, "manifest", folds, 0.3)
        self.assertFalse(evaluation_epoch("crossfit", 1, 2))
        self.assertTrue(evaluation_epoch("crossfit", 2, 2))
        self.assertTrue(evaluation_epoch("screen", 1, 2))

    def test_in_domain_initialisation_cannot_be_labelled_crossfit(self):
        require_crossfit_base("crossfit", True, QWEN_PRETRAINED_NATIVE_SHA256)
        require_crossfit_base("screen", True, "asr2")
        for candidate in ("Q-X", "ASR2"):
            rows, folds = fixture(candidate)
            verify(rows, "manifest", folds, 0.3)
            for fold in folds.values():
                fold[0]["initial_weights_sha256"] = "asr2"
            with self.assertRaisesRegex(ValueError, "in-domain"):
                verify(rows, "manifest", folds, 0.3)

    def test_suspiciously_clean_transcripts_block_delivery(self):
        rows, folds = fixture()
        for _, _, transcripts in folds.values():
            for row in transcripts:
                row["text"] = "abcd"
        with self.assertRaisesRegex(ValueError, "below half"):
            verify(rows, "manifest", folds, 0.3)
        for baseline in (0, -1, float("nan"), float("inf")):
            with self.subTest(baseline=baseline), self.assertRaises(ValueError):
                verify(rows, "manifest", folds, baseline)


if __name__ == "__main__":
    unittest.main()
