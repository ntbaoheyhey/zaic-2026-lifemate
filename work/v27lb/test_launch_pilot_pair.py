"""Keep pilot launch quota conservative without rewriting existing claims."""
import copy
import unittest
from datetime import datetime

from launch_pilot_pair_r02 import (
    JOBS,
    input_slug,
    physical_reservations,
    require_window,
)


class PilotLaunchTest(unittest.TestCase):
    def test_each_input_slug_fits_sdk_and_stays_unique(self):
        slugs = [input_slug(job) for job in JOBS.values()]
        self.assertEqual(len(set(slugs)), 2)
        self.assertTrue(all(6 <= len(s) <= 50 and s.startswith('zaic26-v27lb-') for s in slugs))
        with self.assertRaises(ValueError):
            input_slug('../unregistered')

    def test_existing_export_reserves_physical_cap_and_preserves_claim(self):
        doc = {'claims': [{'job': 'v27lb-soup-g1a-g1b-merge-01', 'account': 'acc21',
                           'status': 'running', 'gpu_hours_estimate': 1}]}
        before = copy.deepcopy(doc)
        self.assertEqual(physical_reservations(doc, 'acc21')['claims'][0]['gpu_hours_estimate'], 2)
        self.assertEqual(doc, before)

    def test_unknown_active_job_refused(self):
        with self.assertRaises(ValueError):
            physical_reservations({'claims': [{'job': 'unknown-job', 'account': 'acc21',
                                               'status': 'running', 'gpu_hours_estimate': 1}]}, 'acc21')

    def test_other_lane_transfer_and_late_run_refused(self):
        lanes = {'lanes': {'B': {'accounts': ['acc18', 'acc21']}}, 'transfers': []}
        stamp = datetime.fromisoformat('2026-11-16T13:00:00+07:00')
        for account, seconds in [('acc4', 5400), ('acc18', 11520)]:
            with self.subTest(account=account), self.assertRaises(ValueError):
                require_window(account, lanes, seconds, '2026-11-16T16:00:00+07:00', stamp)
        lanes['transfers'] = [{'account': 'acc21', 'from': 'B'}]
        with self.assertRaises(ValueError):
            require_window('acc21', lanes, 5400, '2026-11-16T16:00:00+07:00', stamp)


if __name__ == '__main__':
    unittest.main()
