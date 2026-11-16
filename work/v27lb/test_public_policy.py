"""Regression boundaries for the user-authorized public handoff policy."""
import unittest

from public_policy import delivery_reasons


class PublicPolicyTests(unittest.TestCase):
    def test_old_identity_hold_is_void(self):
        self.assertEqual(delivery_reasons({'status': 'MEASURED', 'delta': -1.0},
            [{'samples': 634, 'identical_final_states': 621}]), [])

    def test_identity98_is_a_hold(self):
        self.assertTrue(delivery_reasons({'status': 'MEASURED', 'delta': 6.0},
            [{'samples': 634, 'identical_final_states': 622}]))

    def test_a152_boundary_and_invalid_values(self):
        identity = [{'samples': 634, 'identical_final_states': 470}]
        for value in (-1.0000001, float('nan'), None, True):
            with self.subTest(value=value):
                self.assertTrue(delivery_reasons({'status': 'MEASURED', 'delta': value}, identity))
        self.assertEqual(delivery_reasons({'status': 'MEASURED', 'delta': -1.0}, identity), [])

    def test_only_recomputed_pilot_pass_is_accepted(self):
        identity = [{'samples': 634, 'identical_final_states': 560}]
        pilot = {'status': 'PILOT_PASS', 'pilot_gate': 'PASS', 'raw_child_and_parent_reexecuted': True}
        self.assertEqual(delivery_reasons(pilot, identity), [])
        for changed in ({'pilot_gate': 'FAIL'}, {'raw_child_and_parent_reexecuted': False},
                        {'status': 'PENDING'}):
            self.assertTrue(delivery_reasons({**pilot, **changed}, identity))

    def test_missing_inventory_blocks(self):
        self.assertTrue(delivery_reasons({'status': 'MEASURED', 'delta': 1.0}, []))


if __name__ == '__main__':
    unittest.main()
