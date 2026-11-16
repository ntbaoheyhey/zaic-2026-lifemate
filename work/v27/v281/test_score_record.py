import unittest
from record_score import debit, parse_score


class ScoreTests(unittest.TestCase):
    def test_exact_header_and_no_other_changes(self):
        text = 'Sun left 0 / 12 | Mon left 16 / 20\nHistory score 58.33000; prior 17 / 20.\n'
        changed, before, after = debit(text)
        self.assertEqual((before, after), (16, 15))
        self.assertEqual(changed, text.replace('Mon left 16', 'Mon left 15'))

    def test_invalid_budget_or_score_refused(self):
        for text in ('Mon left 16', 'Sun left 0 / 12 | Mon left 0 / 20\n'):
            with self.assertRaises(ValueError): debit(text)
        for value in ('NaN', 'Infinity', '-1', '100.01'):
            with self.assertRaises(ValueError): parse_score(value)
        self.assertEqual(parse_score('58.83000'), 58.83)


if __name__ == '__main__': unittest.main()
