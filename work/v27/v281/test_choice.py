import unittest
from datetime import datetime
from unittest.mock import patch
import model_choice
import swap_policy


class Choice(unittest.TestCase):
    def test_early_choice_writes_nothing(self):
        early = datetime.fromisoformat('2026-11-16T17:59:59+07:00')
        with patch.object(model_choice, 'now', return_value=early), patch.object(model_choice, 'write') as writer:
            with self.assertRaises(AssertionError):
                model_choice.choose()
            writer.assert_not_called()

    def test_early_build_refuses_before_file_read(self):
        early = datetime.fromisoformat('2026-11-16T17:59:59+07:00')
        with patch.object(swap_policy, 'now', return_value=early), patch.object(swap_policy, 'load') as reader:
            with self.assertRaises(AssertionError):
                swap_policy.require_final_choice('s81')
            reader.assert_not_called()

    def test_rank_prefers_score_then_fixed_timing_ties(self):
        rows = {
            's81': {'candidate': 's81', 'eligible': True, 'score': 59, 'timeouts_at_50s': 1, 'T4_over_27_5s': 50},
            's82': {'candidate': 's82', 'eligible': True, 'score': 59, 'timeouts_at_50s': 0, 'T4_over_27_5s': 70},
            's83': {'candidate': 's83', 'eligible': False, 'score': 60, 'timeouts_at_50s': 4, 'T4_over_27_5s': 50}}
        with patch.object(swap_policy, 'candidate', side_effect=lambda key: rows[key]):
            self.assertEqual(swap_policy.leaderboard()[1]['candidate'], 's82')
            rows['s81']['score'] = 59.1
            self.assertEqual(swap_policy.leaderboard()[1]['candidate'], 's81')


if __name__ == '__main__':
    unittest.main()
