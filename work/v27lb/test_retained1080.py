"""Reject c720, unowned accounts and scope leakage in the c1080 adapters."""
import copy
import unittest

import launch_retained1080_pair as launcher
import retained1080_operations as operations
from retained1080_plan_contract import JOBS, installed, require_public
from retained_middle import ROOT, load


class Retained1080Tests(unittest.TestCase):
    def public(self):
        plan = load(ROOT / 'outputs/kaggle/v26a-g1d-c1440-public-01/launch/plan.local.json')
        plan.update(job=JOBS['public'], session='V27LB')
        plan['g1_checkpoint'] = load(ROOT / 'outputs/handoff/v22/C/v27C-v27lb-g1d-c1080-checkpoint.json')['binding']
        return plan

    def test_real_binding_and_wrong_checkpoint(self):
        public = self.public()
        require_public(public)
        for key, value in (('mode', 'continuation'), ('sources_seen', 720),
                           ('prefix', 'fit/checkpoints/c00000720'), ('job', 'wrong')):
            changed = copy.deepcopy(public)
            changed['g1_checkpoint'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_public(changed)
        for key, value in (('training', True), ('session', 'V27'), ('g1_soup', {})):
            changed = copy.deepcopy(public)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_public(changed)

    def test_matched_contract_restores_after_refusal(self):
        import v26a_score
        import v27a_final_a152

        before = (v26a_score.standalone_checkpoint, v27a_final_a152.matched_spec,
                  v27a_final_a152.checked_public, v27a_final_a152.retained_contract)
        with installed(), self.assertRaises(ValueError):
            v27a_final_a152.matched_spec({'job': 'other'}, self.public(), 'unused')
        self.assertEqual(before, (v26a_score.standalone_checkpoint, v27a_final_a152.matched_spec,
                                  v27a_final_a152.checked_public, v27a_final_a152.retained_contract))

    def test_launcher_ownership_and_isolation(self):
        self.assertEqual(launcher.ACCOUNTS, {'public': 'acc20', 'a152': 'acc21'})
        before = launcher.driver.JOBS, launcher.driver.ACCOUNTS, launcher.driver.local_contract
        with launcher.configured():
            self.assertEqual(launcher.driver.JOBS, JOBS)
            for job in JOBS.values():
                self.assertLessEqual(len(launcher.input_slug(job)), 50)
            with self.assertRaises(ValueError):
                launcher.input_slug('v27lb-g1d-c720-public-01')
        self.assertEqual(before, (launcher.driver.JOBS, launcher.driver.ACCOUNTS,
                                  launcher.driver.local_contract))

    def test_collector_scope_and_byte_limits(self):
        before = operations.collector.JOBS, operations.scorer.JOBS
        with operations.configured():
            self.assertEqual(operations.collector.JOBS, JOBS)
            with self.assertRaises(ValueError):
                operations.collector.identity('v27lb-g1d-c720-public-01')
            with self.assertRaises(ValueError):
                operations.collector.selection({'p0/public.jsonl': 65 * 2**20})
            self.assertEqual(operations.collector.selection({'model.safetensors': 10**10}), {})
        self.assertEqual(before, (operations.collector.JOBS, operations.scorer.JOBS))


if __name__ == '__main__':
    unittest.main()
