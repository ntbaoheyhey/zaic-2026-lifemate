import copy
import unittest
from common import HERE, job, load, REGISTRY
from dossier_contract import selected_parents


class Parents(unittest.TestCase):
    def test_actual_two_and_four_parent_metadata(self):
        for key in ('s81', 's82', 's83'):
            spec = load(HERE / 'exports' / job(key, 'merge') / 'plan.local.json')['spec']
            self.assertEqual([p['count'] for p in selected_parents(key, spec)], REGISTRY[key]['counts'])

    def test_swapped_checkpoint_hash_refuses(self):
        spec = copy.deepcopy(load(HERE / 'exports' / job('s81', 'merge') / 'plan.local.json')['spec'])
        spec['soup']['second']['checkpoint_record_sha256'] = spec['checkpoint_record_sha256']
        with self.assertRaises(AssertionError):
            selected_parents('s81', spec)

    def test_missing_parent_refuses(self):
        spec = copy.deepcopy(load(HERE / 'exports' / job('s83', 'merge') / 'plan.local.json')['spec'])
        spec['soup']['additional'].pop()
        with self.assertRaises((AssertionError, ValueError)):
            selected_parents('s83', spec)


if __name__ == '__main__':
    unittest.main()
