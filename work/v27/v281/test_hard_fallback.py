import unittest
from datetime import datetime
from hard_fallback import allowed


class Deadline(unittest.TestCase):
    def test_no_early_fallback(self):
        self.assertFalse(allowed(datetime.fromisoformat('2026-11-16T21:59:59+07:00'), 's81', None))

    def test_hard_deadline_requires_missed_swap(self):
        stamp = datetime.fromisoformat('2026-11-16T22:00:00+07:00')
        self.assertTrue(allowed(stamp, 's81', None))
        self.assertTrue(allowed(stamp, 's82', {'verdict': 'NO-GO'}))
        self.assertFalse(allowed(stamp, 'c720', None))

    def test_on_time_C4_blocks_fallback(self):
        stamp = datetime.fromisoformat('2026-11-16T22:01:00+07:00')
        self.assertFalse(allowed(stamp, 's83', {'verdict': 'GO', 'time': '2026-11-16T22:00:00+07:00'}))
        self.assertTrue(allowed(stamp, 's83', {'verdict': 'GO', 'time': '2026-11-16T22:00:01+07:00'}))


if __name__ == '__main__':
    unittest.main()
