import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import qualified_choice as q


class QualifiedChoice(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.here = self.root / 'work/v27/v281'
        self.c = self.root / 'outputs/handoff/v22/C'
        self.report_path = self.here / 'qualification/s82/parity-checker/parity.json'
        self.review_path = self.c / 'v27C-s82-full-parity-v281.json'
        self.source = self.here / 'qualification/s82/source/release.json'
        self.source_review = self.c / 'v27C-s82-parity-source-v281.json'
        self.save(self.source, {})
        self.save(self.source_review, {'verdict': 'GO'})
        jobs, raw = [], {}
        for i in range(5):
            job = f'v27b-s82-test-{i}'
            jobs.append({'job': job, 'candidate': 's82'})
            collected = self.root / f'outputs/kaggle/{job}/collected/collection.json'
            checker = self.c / f'v27C-{job}-raw-v281.json'
            self.save(collected, {'job': job})
            self.save(checker, {'verdict': 'GO', 'separate_checker': True, 'collection_sha256': q.sha(collected)})
            raw[job] = {'raw_checker_sha256': q.sha(checker), 'collection_sha256': q.sha(collected)}
        self.save(self.here / 'parity-registry.json', {'jobs': jobs})
        self.report = {
            'p50': {'samples': 634, 'identical': 634, 'differences': [], 'v28_identity_pass': True,
                    'permitted_hard_timeout_prefixes': 0, 'all_identical': True},
            'p30': {'production_evidence_pass': True, 'unexpected': [], 'production_evidence_issues': []},
            'notebook': {'predictions_identical': 317, 'all_predictions_identical': True, 'full_shard_verified': True},
            'runtime_binding': {'status': 'PASS', 'gpu_measurement': True},
            'notebook_execution': {'cells_executed': 4, 'all_cells_unchanged': True},
            'kit_validation': {'p50': {'exit_code': 0}, 'p30': {'exit_code': 0}},
            'timeouts_at_50s': 0, 'T4_over_27_5s': 60, 'timing_acceptance': {'user_approved': False},
        }
        self.review = {
            'candidate': 's82', 'separate_checker': True, 'producer_metrics_read': False,
            'source_checker_sha256': q.sha(self.source_review), 'qualified_release_sha256': q.sha(self.source),
            'parity_report': str(self.report_path.relative_to(self.root)), 'raw_evidence': raw,
            'timing_exception_user_approved': False,
        }
        self.refresh()
        self.rows = [{'candidate': 's82', 'eligible': True, 'score': 59.02, 'timeouts_at_50s': 0, 'T4_over_27_5s': 60},
                     {'candidate': 's81', 'eligible': False, 'score': 58.18}]
        self.root_patch = patch.object(q, 'ROOT', self.root)
        self.here_patch = patch.object(q, 'HERE', self.here)
        self.root_patch.start(); self.here_patch.start()
        self.addCleanup(self.root_patch.stop); self.addCleanup(self.here_patch.stop)

    def save(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def refresh(self):
        self.save(self.report_path, self.report)
        identity, timing = q.decision(self.report, self.report['timeouts_at_50s'], self.report['T4_over_27_5s'])
        self.review.update(parity_sha256=q.sha(self.report_path), identity_gate_pass=identity,
                           timing_ship_gate_pass=timing, timing_ship_gate_authorized=timing,
                           verdict='GO' if identity and timing else 'NO-GO',
                           timeouts_at_50s=self.report['timeouts_at_50s'], T4_over_27_5s=self.report['T4_over_27_5s'])
        self.save(self.review_path, self.review)

    def test_checked_good_candidate_is_selected(self):
        rows, best = q.qualified_leaderboard(self.rows)
        self.assertEqual(best['candidate'], 's82')
        self.assertTrue(rows[0]['final_eligible'])
        self.assertFalse(rows[1]['final_eligible'])

    def test_failed_identity_excludes_best_public_score(self):
        self.report['p50']['v28_identity_pass'] = False
        self.refresh()
        rows, best = q.qualified_leaderboard(self.rows)
        self.assertIsNone(best)
        self.assertTrue(rows[0]['eligible'])
        self.assertFalse(rows[0]['final_eligible'])
        self.assertEqual(rows[0]['parity_status'], 'NO-GO')

    def test_timing_failure_cannot_use_c720_exception(self):
        self.report['timeouts_at_50s'] = 4
        self.refresh()
        self.assertIsNone(q.qualified_leaderboard(self.rows)[1])
        self.review['timing_exception_user_approved'] = True
        self.save(self.review_path, self.review)
        with self.assertRaises(AssertionError):
            q.qualified_leaderboard(self.rows)

    def test_missing_full_checker_refuses(self):
        self.review_path.unlink()
        with self.assertRaisesRegex(AssertionError, 'Wait for independent'):
            q.qualified_leaderboard(self.rows)

    def test_producer_verdict_cannot_replace_checker(self):
        self.review['separate_checker'] = False
        self.save(self.review_path, self.review)
        with self.assertRaises(AssertionError):
            q.qualified_leaderboard(self.rows)

    def test_tampered_report_is_refused(self):
        self.report_path.write_text(self.report_path.read_text() + ' ')
        with self.assertRaises(AssertionError):
            q.qualified_leaderboard(self.rows)

    def test_tampered_raw_receipt_is_refused(self):
        path = self.c / 'v27C-v27b-s82-test-0-raw-v281.json'
        path.write_text(path.read_text() + ' ')
        with self.assertRaises(AssertionError):
            q.qualified_leaderboard(self.rows)

    def test_forged_go_cannot_hide_failed_identity(self):
        self.report['p50']['v28_identity_pass'] = False
        self.refresh()
        self.review.update(verdict='GO', identity_gate_pass=True)
        self.save(self.review_path, self.review)
        with self.assertRaises(AssertionError):
            q.qualified_leaderboard(self.rows)


if __name__ == '__main__':
    unittest.main()
