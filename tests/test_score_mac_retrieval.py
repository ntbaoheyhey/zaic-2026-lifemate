import copy
import json
import tempfile
import unittest
from pathlib import Path

from score_mac_retrieval import (
    identify_arm,
    metadata,
    qualification_gates,
    verify_rows,
    verify_supervisor,
)


class MacScoreTests(unittest.TestCase):
    def test_reverse_cannot_inherit_bm25_gain_without_improving_bm25(self):
        pair = {"delta_points": 5, "ci95": [0, 10]}
        qualification = {"false_empty_candidate": 8, "false_empty_control": 8}
        with self.assertRaisesRegex(ValueError, "BM25 mechanism control"):
            qualification_gates("main-bm25-reverse", pair, qualification)
        for delta, expected in [
            (-1, (False, False)),
            (0, (False, False)),
            (0.5, (False, True)),
            (1, (True, True)),
        ]:
            with self.subTest(delta=delta):
                self.assertEqual(
                    qualification_gates(
                        "main-bm25-reverse",
                        pair,
                        qualification,
                        {"delta_points": delta},
                    ),
                    expected,
                )
        self.assertEqual(
            qualification_gates(
                "main-bm25-reverse",
                {**pair, "delta_points": 0},
                qualification,
                {"delta_points": 2},
            ),
            (False, False),
        )
        self.assertEqual(
            qualification_gates("main-mmr-quota", pair, qualification), (True, True)
        )

    def pin(self, policy=None):
        pin = {"retrieval": "bm25_request_history_v1"}
        if policy is not None:
            pin.update(v11_policy=policy, policy_source_sha256="f" * 64)
        return pin

    def test_unknown_policy_cannot_masquerade_as_bm25(self):
        with self.assertRaisesRegex(ValueError, "Unknown retrieval policy"):
            identify_arm(self.pin("mmr_quota_typo"))
        self.assertEqual(identify_arm(self.pin()), "main-bm25")
        mmr = self.pin("mmr_quota")
        mmr.update(mmr_lambda=0.7, quota_max_empty=1)
        self.assertEqual(identify_arm(mmr), "main-mmr-quota")
        reverse = self.pin("bm25_reverse")
        reverse["render_order"] = "reverse_after_original_priority_truncation"
        self.assertEqual(identify_arm(reverse), "main-bm25-reverse")

    def test_changed_frozen_parameters_are_rejected(self):
        for pin in [
            {**self.pin("mmr_quota"), "mmr_lambda": 0.8, "quota_max_empty": 1},
            {**self.pin("mmr_quota"), "mmr_lambda": 0.7, "quota_max_empty": 2},
            {**self.pin("bm25_reverse"), "render_order": "reverse_before_truncation"},
            self.pin("quota"),
        ]:
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                identify_arm(pin)

    def rows(self):
        ids = [f"train_{index}" for index in range(152)]
        pin = self.pin()
        predictions = [{"id": sid} for sid in ids]
        traces = [
            {"id": sid, "fewshot": {"bank": pin, "token_budget": 2048, "turns": []}}
            for sid in ids
        ]
        return predictions, traces, ids, pin

    def test_duplicate_predictions_or_traces_cannot_pass_set_comparison(self):
        predictions, traces, ids, pin = self.rows()
        verify_rows(predictions, traces, ids, pin, "main-bm25")
        for p, t in [
            (predictions + [predictions[0]], traces),
            (predictions, traces + [traces[0]]),
            ([predictions[0], *predictions[:-1]], traces),
            (predictions, [traces[0], *traces[:-1]]),
        ]:
            with self.assertRaisesRegex(ValueError, "exactly152"):
                verify_rows(p, t, ids, pin, "main-bm25")

    def test_trace_cannot_claim_different_policy(self):
        predictions, traces, ids, pin = self.rows()
        traces[0]["fewshot"]["bank"] = self.pin("anchor")
        with self.assertRaisesRegex(ValueError, "policy identity"):
            verify_rows(predictions, traces, ids, pin, "main-bm25")

    def test_reverse_trace_needs_render_evidence(self):
        predictions, traces, ids, pin = self.rows()
        turn = {
            "source_ids": ["a", "b"],
            "prompt_tokens": 200,
            "rendered_source_ids": ["b", "a"],
            "rendered_prompt_tokens": 200,
        }
        traces[0]["fewshot"]["turns"] = [turn]
        verify_rows(predictions, traces, ids, pin, "main-bm25-reverse")
        for key, bad in [
            ("rendered_source_ids", ["a", "b"]),
            ("rendered_prompt_tokens", 201),
        ]:
            changed = copy.deepcopy(traces)
            changed[0]["fewshot"]["turns"][0][key] = bad
            with self.assertRaisesRegex(ValueError, "rendered evidence"):
                verify_rows(predictions, changed, ids, pin, "main-bm25-reverse")

    def test_incomplete_metadata_rejected_before_scoring(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.jsonl"
            for status, samples in [("running", 152), ("complete", 151)]:
                path.with_suffix(".run.json").write_text(
                    json.dumps({"status": status, "samples": samples})
                )
                with self.assertRaisesRegex(ValueError, "complete152"):
                    metadata(path)

    def test_supervisor_must_finish_successfully_for_exact_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            candidate = Path("outputs/candidate.jsonl")
            record = {
                "status": "complete",
                "returncode": 0,
                "command": ["infer", "--output", str(candidate)],
            }
            path.write_text(json.dumps(record))
            verify_supervisor(path, candidate)
            for patch in [
                {"status": "running"},
                {"returncode": 1},
                {"command": ["infer", "--output"]},
                {"command": ["infer", "--output", "outputs/other.jsonl"]},
            ]:
                path.write_text(json.dumps({**record, **patch}))
                with self.assertRaisesRegex(ValueError, "terminal supervisor"):
                    verify_supervisor(path, candidate)


if __name__ == "__main__":
    unittest.main()
