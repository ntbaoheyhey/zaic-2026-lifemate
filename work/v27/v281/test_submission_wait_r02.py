import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
import model_choice
import submission_wait as guard


class WaitRule(unittest.TestCase):
    def setUp(self):
        self.collection = {'job': 'j', 'remote_status': 'COMPLETE', 'notebook_version': 1}
        self.review = {'job': 'j', 'separate_checker': True, 'verdict': 'GO', 'collection_sha256': 'pin'}

    def test_complete_checked_submission(self):
        self.assertTrue(guard.check_terminal('j', self.collection, self.review, 'pin')['submission_success'])

    def test_running_and_queued_refused(self):
        for state in ('RUNNING', 'QUEUED'):
            with self.subTest(state=state), self.assertRaises(AssertionError):
                guard.check_terminal('j', {**self.collection, 'remote_status': state}, self.review, 'pin')

    def test_unchecked_or_tampered_receipts_refused(self):
        for change in ({'separate_checker': False}, {'collection_sha256': 'changed'}, {'job': 'other'}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                guard.check_terminal('j', self.collection, {**self.review, **change}, 'pin')

    def test_failed_job_is_never_a_success(self):
        result = guard.check_terminal('j', {**self.collection, 'remote_status': 'ERROR'},
                                      {**self.review, 'verdict': 'NO-GO'}, 'pin')
        self.assertFalse(result['submission_success'])

    def test_error_cannot_have_successful_raw_review(self):
        with self.assertRaises(AssertionError):
            guard.check_terminal('j', {**self.collection, 'remote_status': 'ERROR'}, self.review, 'pin')

    def test_after_1800_without_all_results_cannot_choose_or_freeze(self):
        with tempfile.TemporaryDirectory() as directory:
            here = Path(directory)
            (here / 'user-wait-submissions.json').write_text(json.dumps({
                'clock_only_1800_freeze_superseded': True,
                'score_timing_binding_and_shipping_gates_unchanged': True,
            }))
            (here / 'parity-registry.json').write_text(json.dumps({
                'jobs': [{'job': f'j{i}', 'candidate': ('s81','s82','s83')[i//5]} for i in range(15)],
            }))
            with (
                patch.object(guard, 'HERE', here),
                patch.object(guard, 'ROOT', here),
                patch.object(model_choice, 'now', return_value=model_choice.FREEZE + timedelta(minutes=10)),
                patch.object(model_choice, 'write') as write,
            ):
                with self.assertRaisesRegex(AssertionError, 'Wait for terminal collection'):
                    model_choice.choose()
                with self.assertRaisesRegex(AssertionError, 'Wait for terminal collection'):
                    model_choice.freeze_swap()
                write.assert_not_called()

    def test_optional_unlaunched_s84_is_excluded(self):
        rows = [{'job': f'{key}-{i}', 'candidate': key}
                for key in ('s81','s82','s83','s84') for i in range(5)]
        selected = guard.select_jobs(rows)
        self.assertEqual(len(selected), 15)
        self.assertNotIn('s84', {r['candidate'] for r in selected})

    def test_duplicate_registered_job_refused(self):
        rows = [{'job': f'{key}-{i}', 'candidate': key}
                for key in ('s81','s82','s83') for i in range(5)]
        rows[-1]['job'] = rows[0]['job']
        with self.assertRaises(AssertionError):
            guard.select_jobs(rows)


if __name__ == '__main__':
    unittest.main()
