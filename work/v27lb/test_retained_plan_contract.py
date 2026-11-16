"""Boundary tests for the narrowly scoped retained host adapter."""
import copy
import unittest

from retained_middle import ROOT, load
from retained_plan_contract import JOBS, installed, require_public


class RetainedPlanTests(unittest.TestCase):
    def public(self):
        plan = load(ROOT / 'outputs/kaggle/v26a-g1d-c1440-public-01/launch/plan.local.json')
        plan.update(job=JOBS['public'], session='V27LB')
        plan['g1_checkpoint'] = load(ROOT / 'outputs/handoff/v22/C/v27C-v27lb-g1d-c720-checkpoint.json')['binding']
        return plan

    def test_exact_binding_boundary(self):
        plan = self.public()
        require_public(plan)
        for key, value in [('job', 'v26a-g1d-c720-public-01'), ('session', 'V27'), ('training', True),
                           ('g1_soup', {'parents': []})]:
            changed = copy.deepcopy(plan)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_public(changed)
        for key, value in [('mode', 'continuation'), ('sources_seen', 1080), ('job', 'other'),
                           ('prefix', 'fit/checkpoints/c00001440')]:
            changed = copy.deepcopy(plan)
            changed['g1_checkpoint'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_public(changed)

    def test_scoped_adapter_restores_originals_and_refuses_unknown_pair(self):
        import v26a_score
        import v27a_final_a152

        before = (v26a_score.standalone_checkpoint, v27a_final_a152.matched_spec,
                  v27a_final_a152.checked_public, v27a_final_a152.retained_contract)
        public = self.public()
        with installed():
            with self.assertRaises(ValueError):
                v27a_final_a152.matched_spec({'job': 'other'}, public, 'unused')
            self.assertIs(v27a_final_a152.retained_contract, before[3])
        self.assertEqual(before, (v26a_score.standalone_checkpoint, v27a_final_a152.matched_spec,
                                  v27a_final_a152.checked_public, v27a_final_a152.retained_contract))


if __name__ == '__main__':
    unittest.main()
