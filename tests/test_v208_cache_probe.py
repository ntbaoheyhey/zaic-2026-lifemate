import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from v208_cache_probe import cache_verdict


class CacheProbeTests(unittest.TestCase):
    def setUp(self):
        self.ids = [str(i) for i in range(20)]
        self.panels = {
            arm: {"complete": True, "score": 60.0}
            for arm in ("unmerged", "cached")
        }
        self.traces = {
            arm: [{"id": sid, "elapsed_seconds": seconds} for sid in self.ids]
            for arm, seconds in (("unmerged", 10.0), ("cached", 9.0))
        }

    def test_exact_speed_boundary_allows_quality_pilot_only(self):
        result = cache_verdict(self.ids, self.panels, self.traces)
        self.assertEqual(result["status"], "PASS_CACHE_PILOT")
        self.assertFalse(result["promotion"])
        self.assertFalse(result["changes_running_gate_stack"])

    def test_faster_but_less_correct_or_unsafe_cannot_pass(self):
        self.panels["cached"]["score"] = 59.99
        self.assertEqual(
            cache_verdict(self.ids, self.panels, self.traces)["status"],
            "FAIL_CACHE_PILOT",
        )
        self.panels["cached"]["score"] = 60
        for field in ("execution_error", "timed_out"):
            traces = copy.deepcopy(self.traces)
            traces["cached"][0][field] = True
            self.assertEqual(
                cache_verdict(self.ids, self.panels, traces)["status"],
                "FAIL_CACHE_PILOT",
            )

    def test_incomplete_reordered_nonfinite_evidence_is_rejected(self):
        for ids in (self.ids[:-1], self.ids[::-1]):
            with self.assertRaises(ValueError):
                cache_verdict(ids, self.panels, self.traces)
        self.panels["cached"]["complete"] = False
        with self.assertRaises(ValueError):
            cache_verdict(self.ids, self.panels, self.traces)
        self.panels["cached"].update(complete=True, score=float("nan"))
        with self.assertRaises(ValueError):
            cache_verdict(self.ids, self.panels, self.traces)

    def test_interaction_uses_the_selected_merged_baseline(self):
        self.panels["merged"] = self.panels.pop("unmerged")
        self.traces["merged"] = self.traces.pop("unmerged")
        # Passing against the slower unmerged arm must not pass against I08.
        for row in self.traces["merged"]:
            row["elapsed_seconds"] = 9.0
        with self.assertRaises(ValueError):
            cache_verdict(self.ids, self.panels, self.traces)
        result = cache_verdict(
            self.ids, self.panels, self.traces, baseline="merged"
        )
        self.assertEqual(result["status"], "FAIL_CACHE_PILOT")
        self.assertEqual(result["baseline"], "merged")
        for row in self.traces["cached"]:
            row["elapsed_seconds"] = 8.0
        self.assertEqual(
            cache_verdict(self.ids, self.panels, self.traces, baseline="merged")["status"],
            "PASS_CACHE_PILOT",
        )
