"""Protect B ownership and complete runtime before using a checked plan."""
import copy
import unittest
from datetime import datetime

from launch_measurement import require_window


class LaunchBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.lanes = {'lanes': {'B': {'accounts': ['acc8', 'acc16']}}, 'transfers': []}
        self.stamp = datetime.fromisoformat('2026-11-16T12:00:00+07:00')
        self.end = '2026-11-16T16:00:00+07:00'

    def test_full_runtime_fits(self):
        require_window('acc16', self.lanes, 11520, self.end, self.stamp)

    def test_other_lane_and_transferred_account_refused(self):
        with self.assertRaises(ValueError):
            require_window('acc4', self.lanes, 11520, self.end, self.stamp)
        lanes = copy.deepcopy(self.lanes)
        lanes['transfers'] = [{'account': 'acc16', 'from': 'B', 'to': 'A'}]
        with self.assertRaises(ValueError):
            require_window('acc16', lanes, 11520, self.end, self.stamp)

    def test_insufficient_runtime_and_naive_time_refused(self):
        for stamp in (self.stamp.replace(hour=13), self.stamp.replace(tzinfo=None)):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                require_window('acc16', self.lanes, 11520, self.end, stamp)


if __name__ == '__main__':
    unittest.main()
