"""Reject unsafe retained-source mutations using the existing raw fixture."""
import copy
import unittest

from retained_middle import JOB, ROOT, contract, load, select, sha


class RetainedBoundaryTests(unittest.TestCase):
    def fixture(self, count=720):
        raw = ROOT / 'outputs/kaggle' / JOB / 'collected'
        prefix = raw / f'fit/checkpoints/c{count:08d}'
        return [count, load(raw / 'g1-spec.json'),
                load(ROOT / 'outputs/handoff/v22/C/v27C-g1d-final-checkpoint.json')['binding'],
                load(raw.parent / 'launch/plan.local.json'), load(prefix / 'training.json'),
                load(prefix / 'input-provenance.json'), load(raw / 'fit/training-finished.json'),
                sha(prefix / 'training.json'), sha(prefix / 'input-provenance.json')]

    def test_exact_records_preserve_source_and_change_adapter(self):
        for count in (720, 1080):
            args = self.fixture(count)
            before = copy.deepcopy(args)
            spec, binding = select(*args)
            self.assertEqual(args, before)
            self.assertTrue(contract(binding))
            self.assertEqual(spec['adapter_sha256'], args[4]['adapter_sha256'])
            self.assertNotEqual(spec['adapter_sha256'], args[1]['adapter_sha256'])
            self.assertNotIn('spec_sha256', binding)

    def test_other_cursor_and_position_drift_rejected(self):
        for cursor in (360, 1440, 2600, True):
            args = self.fixture()
            args[0] = cursor
            with self.assertRaises(ValueError):
                select(*args)
        for field, value in [('cursor', 721), ('sources_seen', 1080), ('updates', 179),
                             ('attempted_updates', 181), ('skips', 1), ('epoch', 1)]:
            args = self.fixture()
            args[4]['state'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                select(*args)

    def test_nonfinite_or_different_trajectory_rejected(self):
        for field, value in [('training_seconds', float('nan')), ('training_seconds', float('inf')),
                             ('training_seconds', 0), ('fingerprint', 'other'),
                             ('nonfinite_loss', True), ('nonfinite_gradient', True)]:
            args = self.fixture()
            args[4]['state'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                select(*args)
        args = self.fixture()
        args[6]['stop'] = 'wall-time'
        with self.assertRaises(ValueError):
            select(*args)

    def test_provenance_init_and_adapter_rejected(self):
        for field in ('job', 'file_pins', 'g1_review', 'base_pins'):
            args = self.fixture()
            args[5][field] = 'changed'
            with self.subTest(field=field), self.assertRaises(ValueError):
                select(*args)
        args = self.fixture()
        args[3]['init_spec']['job'] = 'v22a-f4-seg02-r02'
        with self.assertRaises(ValueError):
            select(*args)
        args = self.fixture()
        args[4]['adapter_sha256']['adapter_model.safetensors'] = 'bad'
        with self.assertRaises(ValueError):
            select(*args)

    def test_contract_cannot_approve_other_binding(self):
        _, binding = select(*self.fixture())
        for field, value in [('job', 'other'), ('arm', 'G1a'), ('mode', 'pilot'),
                             ('prefix', 'fit/checkpoints/c00001440'),
                             ('retained_from_complete_sources', 1440), ('sources_seen', 1440)]:
            changed = {**binding, field: value}
            with self.subTest(field=field):
                self.assertFalse(contract(changed))


if __name__ == '__main__':
    unittest.main()
