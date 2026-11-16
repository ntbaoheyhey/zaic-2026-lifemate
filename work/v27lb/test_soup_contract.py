"""Reject unsupported lineage/count/gate changes before soup transport exists."""
import copy
import unittest

from soup_contract import require_first_middle


class FirstMiddleTests(unittest.TestCase):
    def setUp(self):
        self.parents = [
            {'job': 'v26a-g1d-final-01', 'arm': 'G1d', 'mode': 'retained', 'sources_seen': 1440,
             'prefix': 'fit/checkpoints/c00001440', 'retained_from_complete_sources': 2600},
            {'job': 'v26a-g1d-pilot-03', 'arm': 'G1d', 'mode': 'pilot', 'sources_seen': 360,
             'prefix': 'fit/checkpoints/c00000360',
             'pilot_gate': {'verdict': 'PASS', 'sources_seen': 360, 'job': 'v26a-g1d-pilot-03'}},
        ]
        self.inits = [{'job': 'F5', 'adapter_sha256': {'weights': 'a'}}] * 2

    def test_exact_pair_in_either_order(self):
        require_first_middle(self.parents, self.inits)
        require_first_middle(list(reversed(self.parents)), self.inits)

    def test_wrong_lineage_or_count_is_rejected(self):
        for index, change in ((0, {'sources_seen': 720}), (0, {'retained_from_complete_sources': 1440}),
                              (0, {'arm': 'G1c'}), (1, {'job': 'v26a-g1g-pilot-01'}),
                              (1, {'sources_seen': 284}), (0, {'prefix': 'fit/checkpoints/c00002600'})):
            parents = copy.deepcopy(self.parents)
            parents[index].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                require_first_middle(parents, self.inits)

    def test_failed_or_wrong_pilot_is_rejected(self):
        for change in ({'verdict': 'FAIL'}, {'job': 'other'}, {'sources_seen': 284}):
            parents = copy.deepcopy(self.parents)
            parents[1]['pilot_gate'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                require_first_middle(parents, self.inits)

    def test_distinct_initializer_and_duplicate_checkpoint_rejected(self):
        with self.assertRaises(ValueError):
            require_first_middle(self.parents, [self.inits[0], {'job': 'F4'}])
        with self.assertRaises(ValueError):
            require_first_middle([self.parents[0]] * 2, self.inits)


if __name__ == '__main__':
    unittest.main()
