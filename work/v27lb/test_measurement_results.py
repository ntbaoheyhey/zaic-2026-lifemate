"""Keep result-view links bound to their explicitly named immutable evidence."""
import tempfile
import unittest
from pathlib import Path

from measurement_results import checked_link


class EvidenceViewTest(unittest.TestCase):
    def test_same_target_is_idempotent_and_different_target_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            a, b, link = base / 'a', base / 'b', base / 'view/link'
            a.write_text('a')
            b.write_text('b')
            checked_link(link, a)
            checked_link(link, a)
            with self.assertRaises(ValueError):
                checked_link(link, b)
            self.assertEqual(link.resolve(), a.resolve())

    def test_missing_target_or_existing_file_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            target, link = base / 'target', base / 'link'
            with self.assertRaises(ValueError):
                checked_link(link, target)
            target.write_text('target')
            link.write_text('preserve')
            with self.assertRaises(ValueError):
                checked_link(link, target)
            self.assertEqual(link.read_text(), 'preserve')


if __name__ == '__main__':
    unittest.main()
