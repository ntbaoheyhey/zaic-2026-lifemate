"""Reject wrong seed-repeat parents and initialization before any soup launch."""
import copy
import json
import unittest

from launch_export import HERE
from pilot_pair_contract import PREFIX, matched_spec, require_pair


class PilotPairTest(unittest.TestCase):
    def setUp(self):
        self.rows = [{'job': job, 'arm': 'G1d', 'mode': 'pilot', 'sources_seen': count,
            'prefix': f'fit/checkpoints/c{count:08d}',
            'pilot_gate': {'job': job, 'sources_seen': count, 'verdict': 'PASS'}}
            for job, count in [('v26a-g1d-pilot-03', 360), ('v26a-g1g-pilot-01', 284)]]

    def test_exact_seed2_pair(self):
        require_pair(self.rows, [{'hash': 'same'}] * 2, [1, 2])

    def test_wrong_pair_gate_or_initializer(self):
        for key, value in [('arm', 'G1g'), ('sources_seen', 360), ('mode', 'continuation'),
                           ('job', 'v26a-g1d-pilot-03'), ('pilot_gate', {'verdict': 'FAIL'})]:
            rows = copy.deepcopy(self.rows)
            rows[1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_pair(rows, [{}, {}], [1, 2])
        with self.assertRaises(ValueError):
            require_pair(self.rows, [{'hash': 'a'}, {'hash': 'b'}], [1, 2])

    def test_wrong_order_or_seed(self):
        with self.assertRaises(ValueError):
            require_pair(list(reversed(self.rows)), [{}, {}], [1, 2])
        with self.assertRaises(ValueError):
            require_pair(self.rows, [{}, {}], [1, 1])


class MatchedPilotTest(unittest.TestCase):
    def setUp(self):
        path = HERE / 'evidence-view/outputs/kaggle' / (PREFIX + 'public-01') / 'launch/plan.local.json'
        self.public = json.loads(path.read_text())
        self.plan = copy.deepcopy(self.public)
        self.plan.update(job=PREFIX + 'a152-01',
                         g1_matched_public={'job': self.public['job'], 'plan_sha256': 'public-pin'})

    def test_genuine_pilot_mode_preserved(self):
        before = copy.deepcopy(self.public)
        self.assertEqual(matched_spec(self.plan, self.public, 'public-pin')['soup']['coefficients'], [0.5, 0.5])
        self.assertEqual(self.public, before)
        self.assertEqual(self.plan['g1_checkpoint']['mode'], 'pilot')

    def test_wrong_public_hash_flags_or_bytes_refused(self):
        with self.assertRaises(ValueError):
            matched_spec(self.plan, self.public, 'other-pin')
        for key, value in [('v26_flags', {}), ('g1_soup', {}), ('model', {})]:
            changed = copy.deepcopy(self.plan)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                matched_spec(changed, self.public, 'public-pin')
        self.plan['files']['spec.json'] = 'e30='
        with self.assertRaises(ValueError):
            matched_spec(self.plan, self.public, 'public-pin')

    def test_wrong_pair_and_source_additions_refused(self):
        self.plan['files']['unreviewed.py'] = 'e30='
        with self.assertRaises(ValueError):
            matched_spec(self.plan, self.public, 'public-pin')
        public = copy.deepcopy(self.public)
        public['g1_checkpoint']['mode'] = 'continuation'
        self.plan = copy.deepcopy(public)
        self.plan.update(job=PREFIX + 'a152-01',
                         g1_matched_public={'job': public['job'], 'plan_sha256': 'public-pin'})
        with self.assertRaises(ValueError):
            matched_spec(self.plan, public, 'public-pin')

    def test_real_sealed_a152_review_expands_once(self):
        from pilot_pair_contract import installed
        from transport import installed as transport_installed
        from transport import sealed_b
        from v26a_kaggle import current_review
        from v27a_final_a152 import checked_public

        view = HERE / 'evidence-view'
        a152, _, _ = sealed_b(view / 'outputs/kaggle' / (PREFIX + 'a152-01') / 'launch')
        self.assertTrue(a152['external_assets'])
        self.assertNotIn('spec.json', a152['files'])
        with transport_installed(), installed():
            current_review(view, a152)
            self.assertEqual(checked_public(view, a152)['soup']['coefficients'], [0.5, 0.5])


if __name__ == '__main__':
    unittest.main()
