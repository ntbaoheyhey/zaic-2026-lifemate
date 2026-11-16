"""The final two files share one allowed message window and spacing check."""
import unittest
from datetime import datetime, timedelta

from handoff_last_two import require_time


class BatchWindowTest(unittest.TestCase):
    def test_batch_starts_after_twenty_minutes(self):
        at = datetime.fromisoformat('2026-11-15T23:15:00+07:00')
        require_time(at, at - timedelta(minutes=20))
        with self.assertRaises(ValueError):
            require_time(at, at - timedelta(minutes=19, seconds=59))

    def test_before_and_after_window_refused(self):
        for stamp in ('2026-11-15T23:14:59+07:00', '2026-11-15T23:45:01+07:00'):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                require_time(datetime.fromisoformat(stamp), None)


if __name__ == '__main__':
    unittest.main()
