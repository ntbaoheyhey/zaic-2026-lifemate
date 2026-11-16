import copy
import json
import unittest
from datetime import datetime
from unittest.mock import patch
import parity_admission as admission
from parity_contract import decode, notebook
from v26_release_weights import bind_export, MATCHED
from v26_release_config import CONFIG_PATH
from v24_release_collect import COUNTS


PLAN = {'hard_wall_seconds': 9000, 'physical_gpu_hour_cap': 5, 'mode': 'p50', 'shard': 0}


class AdmissionTests(unittest.TestCase):
    def call(self, claims=(), account='acc4', plan=None):
        return admission.live_admission(None, None, {'claims': list(claims)}, 'V27', account,
                                        plan or PLAN, new_kernel='new', concurrency_path='measured')

    def test_calendar_and_physical_quota(self):
        with patch.object(admission.kaggle_claims, 'live_admission', return_value={
                'inventory_gpu_jobs': [], 'inventory_idle': True, 'gpu_hours_remaining': 6}) as mock:
            self.assertEqual(self.call()['physical_gpu_hours_required_with_reserve'], 6)
            self.assertEqual(mock.call_args.args[5], 2.5)
            self.assertEqual(mock.call_args.kwargs['next_deadline'], admission.FINISH)
        for quota in (5.999, float('nan')):
            with patch.object(admission.kaggle_claims, 'live_admission', return_value={
                    'inventory_gpu_jobs': [], 'inventory_idle': True, 'gpu_hours_remaining': quota}), self.assertRaises(ValueError):
                self.call()

    def test_concurrent_full_caps(self):
        claim = dict(account='acc4', job='old', status='running', session='V27',
                     v281_parity=True, gpu_hours_estimate=2.5, **PLAN)
        for quota, passed in ((11, True), (10.999, False)):
            with patch.object(admission.kaggle_claims, 'live_admission', return_value={
                    'inventory_gpu_jobs': ['old'], 'gpu_hours_remaining': quota}):
                if passed:
                    self.assertEqual(self.call([claim])['existing_full_physical_caps_reserved'], 5)
                else:
                    with self.assertRaises(ValueError): self.call([claim])

    def test_foreign_legacy_and_excluded_refused_before_remote(self):
        for changes in ({'session': 'OTHER'}, {'gpu_hours_estimate': 5}, {'v281_parity': False}):
            claim = dict(account='acc4', job='old', status='running', session='V27',
                         v281_parity=True, gpu_hours_estimate=2.5, **PLAN)
            claim.update(changes)
            with patch.object(admission.kaggle_claims, 'live_admission') as mock, self.assertRaises(ValueError):
                self.call([claim])
            mock.assert_not_called()
        with patch.object(admission.kaggle_claims, 'live_admission') as mock, self.assertRaises(ValueError):
            self.call(account='acc21')
        mock.assert_not_called()

    def test_deadline_and_unchanged_inventory_errors(self):
        self.assertEqual(admission.budget(datetime.fromisoformat('2026-11-16T17:30:00+07:00'), PLAN), 2.5)
        with self.assertRaises(ValueError): admission.budget(datetime.fromisoformat('2026-11-16T17:30:01+07:00'), PLAN)
        with self.assertRaises(ValueError): admission.budget(datetime.fromisoformat('2026-11-16T16:00:00+07:00'), {**PLAN, 'hard_wall_seconds': 7200})
        with patch.object(admission.kaggle_claims, 'live_admission', side_effect=ValueError('unknown GPU')), self.assertRaisesRegex(ValueError, 'unknown GPU'):
            self.call()
        with patch.object(admission.kaggle_claims, 'live_admission', return_value={
                'inventory_gpu_jobs': ['unknown'], 'gpu_hours_remaining': 50}), self.assertRaises(ValueError): self.call()

    def test_p1_cap_and_mixed_concurrent_reserve(self):
        p1 = {'mode': 'p30', 'shard': 1, 'hard_wall_seconds': 7200, 'physical_gpu_hour_cap': 4}
        self.assertEqual(admission.budget(datetime.fromisoformat('2026-11-16T17:30:00+07:00'), p1), 2)
        with self.assertRaises(ValueError): admission.budget(datetime.fromisoformat('2026-11-16T17:30:01+07:00'), p1)
        prior = dict(account='acc4', job='old', status='running', session='V27', v281_parity=True,
                     gpu_hours_estimate=2.5, **PLAN)
        for quota, passed in ((10, True), (9.999, False)):
            with patch.object(admission.kaggle_claims, 'live_admission', return_value={
                    'inventory_gpu_jobs': ['old'], 'gpu_hours_remaining': quota}):
                if passed: self.assertEqual(self.call([prior], plan=p1)['physical_gpu_hours_required_with_reserve'], 10)
                else:
                    with self.assertRaises(ValueError): self.call([prior], plan=p1)
        with patch.object(admission.kaggle_claims, 'live_admission', return_value={
                'inventory_gpu_jobs': [], 'inventory_idle': True, 'gpu_hours_remaining': 5}):
            self.assertEqual(self.call(account='acc10', plan=p1)['wall_cap_hours'], 2)


class TransportTests(unittest.TestCase):
    def test_new_public_reference_binds_speculative_export_without_model_mutation(self):
        fields = {k: 'fixture' for k in MATCHED}
        source = {**fields, 'status': 'source-only', 'source_commit': 'frozen',
                  'controller_config': CONFIG_PATH, 'source_sha256': {CONFIG_PATH: 'config'},
                  'reference_public_sha256': 'b' * 64}
        exported = {**fields, 'status': 'qualification', 'reference_public_sha256': None,
                    'models': {k: {'parameters_conservative': v} for k, v in COUNTS.items()}}
        snapshot = copy.deepcopy(exported)
        result = bind_export(source, exported, 'a' * 64)
        self.assertEqual(result['reference_public_sha256'], 'b' * 64)
        self.assertEqual(result['models'], exported['models'])
        self.assertEqual(exported, snapshot)
        for field in ('checkpoint_spec_sha256', 'packages', 'qualification_panel'):
            bad = copy.deepcopy(exported); bad[field] = 'changed'
            with self.assertRaises(ValueError): bind_export(source, bad, 'a' * 64)

    def test_roundtrip_all_modes_and_output_refusal(self):
        payload = {'release': json.dumps({'source_sha256': {}}), 'overrides': {},
                   'baseline_plan_name': 'fixture.zlib', 'baseline_plan_sha256': 'a' * 64}
        for mode, shard in [('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)]:
            plan = {**PLAN, 'job': 'fixture', 'mode': mode, 'shard': shard,
                    'seconds': 30 if mode == 'p30' else 50}
            nb = notebook(payload, plan)
            self.assertEqual(decode(nb), (payload, plan))
            modified = copy.deepcopy(nb); modified['cells'][0]['outputs'] = [{}]
            with self.assertRaises(ValueError): decode(modified)


if __name__ == '__main__': unittest.main()
