"""Reject under-budgeted or late speculative exports before admission."""
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from launch_export import export_budget


class ExportBudgetTest(unittest.TestCase):
    def test_physical_pair_cap_and_freeze(self):
        stamp = datetime(2026, 11, 15, 23, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))
        cap = {'wall_cap_hours': 1, 'physical_gpu_hour_cap': 2}
        self.assertEqual(export_budget(cap, stamp), (2, '2026-11-16T18:00:00+07:00'))
        for wrong in ({**cap, 'physical_gpu_hour_cap': 1}, {**cap, 'wall_cap_hours': 2}):
            with self.assertRaises(ValueError):
                export_budget(wrong, stamp)
        with self.assertRaises(ValueError):
            export_budget(cap, stamp.replace(day=16, hour=17, minute=1))


if __name__ == '__main__':
    unittest.main()
