"""Refuse unsafe evidence and prove the original export code stays unchanged."""
import ast
import copy
import unittest
from unittest.mock import patch

import retained_export as export


class RetainedExportTests(unittest.TestCase):
    def test_one_literal_change_only(self):
        original = next(node for node in ast.parse((export.HERE / 'prepare_export.py').read_text()).body
                        if isinstance(node, ast.FunctionDef) and node.name == 'prepare')
        adapted = export.adapted_prepare().body[0]
        changed = [node for node in ast.walk(adapted)
                   if isinstance(node, ast.Constant) and node.value == export.NEW_SUFFIX]
        self.assertEqual(len(changed), 1)
        changed[0].value = export.OLD_SUFFIX
        self.assertEqual(ast.dump(original), ast.dump(adapted))

    def test_changed_source_refused(self):
        with patch.object(export, 'sha', return_value='0' * 64), self.assertRaises(ValueError):
            export.adapted_prepare()

    def test_foreign_point_refused(self):
        for point in ('c1440', 'final', '../c720', 'v27lb-g1d-c720-public-01', None):
            with self.subTest(point=point), self.assertRaises(ValueError):
                export.selected(point)

    def test_timing_and_finite_a152_boundaries(self):
        good = {'counters': {'timeouts_at_50s': 1, 'samples_over_27_5s_on_t4': 70},
                'A152': {'delta': -1.0}}
        export.require_timing(good)
        for key, values in (('timeouts_at_50s', (2, -1, True, 1.0)),
                            ('samples_over_27_5s_on_t4', (71, -1, False, float('nan')))):
            for value in values:
                changed = copy.deepcopy(good)
                changed['counters'][key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    export.require_timing(changed)
        for value in (-1.001, float('nan'), float('inf'), True, '-1'):
            changed = copy.deepcopy(good)
            changed['A152']['delta'] = value
            with self.subTest(delta=value), self.assertRaises(ValueError):
                export.require_timing(changed)

    def test_non_go_or_foreign_receipt_refused(self):
        point = 'c720'
        job = export.POINTS[point].JOBS['public']
        source = export.BUS / 'C/v27C-v27lb-soup-g1d-first-g1g-first-public-01-delivery-v279-r01.json'
        review = export.load(source)
        for key, value in (('job', 'foreign'), ('verdict', 'NO-GO'), ('delivery_verdict', 'NO-GO'),
                           ('separate_checker', False), ('producer_metrics_read', True)):
            changed = copy.deepcopy(review)
            changed['job'] = job
            changed[key] = value
            with (patch.object(export, 'load', return_value=changed), self.subTest(key=key),
                  self.assertRaises(AssertionError)):
                export.candidate_evidence(point, export.ROOT)

    def test_missing_result_stops_before_prepare(self):
        # Exercise the guard without requiring a running job to finish or creating export files.
        with (patch.object(export, 'load', side_effect=FileNotFoundError('pending')),
              self.assertRaises(FileNotFoundError)):
            export.candidate_evidence('c720', export.ROOT)

    def test_routing_scope_and_restoration(self):
        operations, _ = export.selected('c720')
        original = export.v26a_public_results.public_evidence
        with (patch.object(operations.scorer, 'evidence_view', return_value=export.ROOT),
              patch.object(export, 'candidate_evidence', return_value=(operations.JOBS['public'], {})),
              export.export_context('c720') as (routed, _)):
            self.assertIs(export.v26a_public_results.public_evidence, routed)
            for repo, job, g1 in ((export.ROOT, 'foreign', True),
                                  (export.HERE, operations.JOBS['public'], True),
                                  (export.ROOT, operations.JOBS['public'], False)):
                with self.assertRaises(ValueError):
                    routed(repo, job, g1=g1)
        self.assertIs(export.v26a_public_results.public_evidence, original)

    def test_terminal_wrapper_refuses_foreign_mode(self):
        with self.assertRaises(ValueError):
            export.collect('c720', 'launch')


if __name__ == '__main__':
    unittest.main()
