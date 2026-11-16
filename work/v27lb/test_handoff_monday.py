"""Boundary and evidence-refusal tests for the Monday delivery adapter."""
import copy
import unittest
from datetime import datetime, timedelta

from handoff_monday import (
    ITEMS,
    OUT,
    checked_review,
    require_budget,
    require_time,
    select_jobs,
    verify_inputs,
)


class MondayHandoffTest(unittest.TestCase):
    def test_calendar_boundaries(self):
        for stamp in ('2026-11-16T00:00:00+07:00', '2026-11-16T17:30:00+07:00'):
            require_time(datetime.fromisoformat(stamp), None)
        for stamp in ('2026-11-15T23:59:59+07:00', '2026-11-16T17:30:01+07:00',
                      '2026-11-17T01:00:00+07:00', '2026-11-16T12:00:00'):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                require_time(datetime.fromisoformat(stamp), None)

    def test_spacing_applies_to_a_batch(self):
        stamp = datetime.fromisoformat('2026-11-16T01:00:00+07:00')
        require_time(stamp, stamp-timedelta(minutes=20))
        for last in (stamp-timedelta(minutes=19, seconds=59), stamp+timedelta(seconds=1)):
            with self.assertRaises(ValueError):
                require_time(stamp, last)

    def test_pending_and_consumed_slots_preserve_six(self):
        full = 'Sun left 0 / 12 | Mon left 20 / 20\n'
        require_budget(full, 13, 13, 1)
        require_budget('Sun left 0 / 12 | Mon left 7 / 20\n', 0, 13, 1)
        for header, pending, handed, count in (
            (full, 14, 14, 1), (full, 13, 13, 2),
            ('Sun left 0 / 12 | Mon left 6 / 20\n', 0, 13, 1),
            ('Sun left 2 / 12 | Mon left 20 / 20\n', 0, 0, 1),
        ):
            with self.subTest(header=header, count=count), self.assertRaises(ValueError):
                require_budget(header, pending, handed, count)

    def test_allowlist_no_duplicate_batch(self):
        jobs = list(ITEMS)
        self.assertEqual(select_jobs(jobs[:4]), jobs[:4])
        self.assertEqual(select_jobs([jobs[-1]]), [jobs[-1]])
        for invalid in ([], [jobs[0], jobs[0]], ['v26a-g1d-final-public-01'], jobs):
            with self.assertRaises(ValueError):
                select_jobs(invalid)

    def test_result_gate_cannot_be_a_launch_receipt(self):
        job = next(iter(ITEMS))
        base = {'job': job, 'verdict': 'GO', 'delivery_verdict': 'GO',
                'separate_checker': True, 'producer_metrics_read': False,
                'delivery_policy': 'v27.9 section P',
                'kit_validation': {'samples': 634, 'kit_validation_exit': 0}}
        for key, value in (('job', 'different'), ('verdict', 'PRODUCED_AWAIT_CHECKER'),
                           ('delivery_verdict', 'NO-GO'), ('separate_checker', False),
                           ('producer_metrics_read', True)):
            review = copy.deepcopy(base)
            review[key] = value
            with self.subTest(key=key), self.assertRaises(AssertionError):
                checked_review(job, review, ITEMS[job][1])
        base['kit_validation']['samples'] = 633
        with self.assertRaises(AssertionError):
            checked_review(job, base, ITEMS[job][1])

    def test_failed_g1g_final_cannot_be_handed(self):
        # The actual terminal failure has no delivery GO; refuse before writing bytes.
        before = set(OUT.glob('*'))
        with self.assertRaises(FileNotFoundError):
            verify_inputs(['v27lb-g1g-final-public-01'], 1)
        self.assertEqual(set(OUT.glob('*')), before)


if __name__ == '__main__':
    unittest.main()
