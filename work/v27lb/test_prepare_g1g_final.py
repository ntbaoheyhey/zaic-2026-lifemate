"""Refuse premature or substituted G1g-final materialization."""
import copy
import unittest

import prepare_g1g_final as factory
from v27a_final_a152 import checked_public


class FinalPreparationTests(unittest.TestCase):
    def fixture(self):
        plan = factory.load(factory.ROOT / 'outputs/kaggle/v26a-g1g-final-01/launch/plan.local.json')
        bp = factory.load(factory.BLUEPRINT)
        claim = {'job': factory.JOB, 'account': 'acc20', 'status': 'done',
                 'last_remote_status': 'COMPLETE', 'notebook_version': 1}
        return plan, bp, claim

    def test_exact_training_and_terminal_contract(self):
        factory.require_training(*self.fixture())
        for key, value in [('status', 'running'), ('last_remote_status', 'ERROR'), ('account', 'acc18'),
                           ('notebook_version', 2), ('job', 'other')]:
            plan, bp, claim = self.fixture()
            claim[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                factory.require_training(plan, bp, claim)

    def test_other_recipe_is_refused(self):
        for kind in ('seed', 'init', 'mode', 'job'):
            plan, bp, claim = self.fixture()
            if kind == 'seed':
                plan['config']['arm']['seed'] = 1
            elif kind == 'init':
                plan['init_spec']['job'] = 'v22a-f4-seg02-r02'
            else:
                plan[kind] = 'other'
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                factory.require_training(plan, bp, claim)

    def test_seal_scope_restores_original_and_rejects_wrong_job(self):
        import v26a_public

        original = v26a_public.seal_public
        with factory.public_seal_scope(), self.assertRaises(ValueError):
            v26a_public.seal_public({'job': 'other'}, b'', factory.HERE / 'unused/launch')
        self.assertIs(v26a_public.seal_public, original)

    def test_existing_final_pair_uses_unmodified_matching(self):
        raw = factory.ROOT / 'outputs/kaggle/v26a-g1d-final-a152-01/launch/plan.local.json'
        plan = factory.load(raw)
        before = copy.deepcopy(plan)
        expected = factory.load(raw.parent / 'cpu-preflight.json')['checkpoint_spec']
        self.assertEqual(checked_public(factory.ROOT, plan), expected)
        self.assertEqual(plan, before)


if __name__ == '__main__':
    unittest.main()
