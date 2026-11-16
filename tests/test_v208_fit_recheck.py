import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v20_g0_cuda import FittedGoldSample, evaluation_runtime
from v208_cache_probe import MergedCachedProbeSample
from v208_fit_recheck import run


class FitRecheckTests(unittest.TestCase):
    def config(self):
        return {
            "initiative": "F1-I10",
            "authorization": "USER-APPROVED v20.8",
            "evaluation_only": True,
            "inference_transform": "untied-merge-cache-i10",
            "source_ids": [str(i) for i in range(100)],
            "excluded_ancestry": ["heldout"],
        }

    def test_transform_preserves_settings_and_rejects_implicit_training_change(self):
        settings = {"config": {"timeout": 30}, "adapter": "retained"}
        before = copy.deepcopy(settings)
        self.assertIs(
            evaluation_runtime({}, settings, Path("out"))[0], FittedGoldSample
        )
        sample, changed, stack = evaluation_runtime(
            self.config(), settings, Path("out")
        )
        self.assertIs(sample, MergedCachedProbeSample)
        self.assertEqual(settings, before)
        self.assertEqual(changed["config"]["timeout"], 30)
        self.assertEqual(changed["adapter"], "retained")
        self.assertTrue(changed["merge"])
        self.assertIn("I10", stack)
        for modification in (
            {"evaluation_only": False},
            {"authorization": "other"},
            {"inference_transform": "unknown"},
        ):
            with self.assertRaisesRegex(ValueError, "Unapproved"):
                evaluation_runtime(self.config() | modification, settings, Path("out"))

    def test_all_panels_and_single_shard_remain_mandatory(self):
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary)
            (bundle / "config.json").write_text(json.dumps(self.config()))
            with patch("v208_fit_recheck.evaluate") as evaluate:
                run(bundle, Path("base"), Path("adapter"), Path("out"))
                evaluate.assert_called_once_with(
                    bundle,
                    Path("base"),
                    Path("adapter"),
                    Path("out"),
                    0,
                    panels=["teacher-forced", "train100", "h50"],
                    num_shards=1,
                )
            (bundle / "config.json").write_text(
                json.dumps(self.config() | {"excluded_ancestry": ["0"]})
            )
            with patch("v208_fit_recheck.evaluate") as evaluate:
                with self.assertRaisesRegex(ValueError, "clean"):
                    run(bundle, Path("base"), Path("adapter"), Path("out"))
                evaluate.assert_not_called()
