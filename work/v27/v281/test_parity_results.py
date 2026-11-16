import copy
import unittest
from derive_parity_collection import derive
from aggregate_parity import decision
from v28_parity_contract import p50_v28


def example():
    return {'p50': {'samples': 634, 'identical': 634, 'differences': [], 'v28_identity_pass': True,
                    'permitted_hard_timeout_prefixes': 0, 'all_identical': True},
        'p30': {'samples': 634, 'production_evidence_pass': True, 'unexpected': [], 'production_evidence_issues': []},
        'notebook': {'predictions_identical': 317, 'all_predictions_identical': True, 'full_shard_verified': True},
        'runtime_binding': {'status': 'PASS', 'gpu_measurement': True},
        'notebook_execution': {'cells_executed': 4, 'all_cells_unchanged': True},
        'kit_validation': {k: {'exit_code': 0} for k in ('p50', 'p30', 'notebook')}}


class ResultTests(unittest.TestCase):
    def test_timing_exception_does_not_transfer(self):
        report = example()
        self.assertEqual(decision(report, 1, 70), (True, True))
        self.assertEqual(decision(report, 4, 66), (True, False))
        self.assertEqual(decision(report, 0, 71), (True, False))

    def test_unexplained_notebook_and_kit_refused(self):
        for section, field, value in [('p30', 'unexpected', ['x']), ('notebook', 'predictions_identical', 316),
                                      ('runtime_binding', 'gpu_measurement', False), ('notebook_execution', 'cells_executed', 3)]:
            report = example(); report[section][field] = value
            self.assertFalse(decision(report, 0, 0)[0])
        report = example(); report['kit_validation']['p50']['exit_code'] = 1
        self.assertFalse(decision(report, 0, 0)[0])

    def test_only_three_verified_prefixes_allowed(self):
        report = example(); proof = {'permitted': True, 'strict_call_prefix': True,
                                    'hard_timeout_confirmed': True, 'measured_timeout_confirmed': True}
        for count, passed in [(1, True), (3, True), (4, False)]:
            report['p50'].update(identical=634-count, differences=[copy.deepcopy(proof) for _ in range(count)],
                                 permitted_hard_timeout_prefixes=count, all_identical=False)
            self.assertEqual(decision(report, 0, 0)[0], passed)
        report['p50'].update(identical=633, differences=[{**proof, 'strict_call_prefix': False}], permitted_hard_timeout_prefixes=1)
        self.assertFalse(decision(report, 0, 0)[0])

    def test_derivation_keeps_raw_bindings_and_no_inherited_candidate(self):
        outputs = derive()
        self.assertEqual(set(outputs), {'collect_parity.py', 'check_parity_result.py'})
        for name, code in outputs.items():
            compile(code, name, 'exec')
            self.assertIn('registered(key, job)', code)
            self.assertIn('checked_plan(key, job)', code)
            self.assertNotIn('599446b343', code)
            self.assertNotIn('kernels_push', code)
        self.assertIn("'failed'", outputs['collect_parity.py'])
        self.assertIn('run_binding(', outputs['check_parity_result.py'])


if __name__ == '__main__': unittest.main()
