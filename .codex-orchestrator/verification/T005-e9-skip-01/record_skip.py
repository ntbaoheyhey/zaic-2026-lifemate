import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from scripts.autopilot_state import append_experiment, atomic_write, now, update_state

v = Path('.codex-orchestrator/verification/T005-e9-skip-01')
before = json.loads((v / 'before.json').read_text())
state = json.loads(Path('outputs/autopilot-state.json').read_text())
report_path = Path('research/lifemate/e9-dev-a-skip-01.json')
event_id = 'T005-E9-skip-01'
assert not report_path.exists()
assert 'Ran 225 tests' in (v / 'unittest.log').read_text()
assert (v / 'unittest.log').read_text().rstrip().endswith('OK')
assert 'All checks passed!' in (v / 'ruff-check.log').read_text()
assert '106 files already formatted' in (v / 'ruff-format.log').read_text()
assert state['p2_v3'] == before['state']['p2_v3']
assert state['p2_stop']['active'] and state['best']['id'] == 'C1'
for p, digest in before['protected_sha256'].items():
    assert hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest, p
journal = Path('research/lifemate/experiments.jsonl').read_bytes()
assert hashlib.sha256(journal).hexdigest() == before['journal_sha256']
events = [json.loads(line) for line in journal.splitlines()]
discards = [r for r in events if r['id'] in before['discard_ids']]
assert len(discards) == 3 and all(r['decision'] == 'discard' for r in discards)
assert not any(r['id'] == event_id for r in events)
at = now()
p2 = state['p2_v3']
reason = ('Skip E9 smoke and full dev-A inference under v3 sections 1.3 and 7.2: '
          'L1, E2n and E3n were discarded consecutively, reaching the three-discard plateau. '
          'P2 is frozen on C1 although only 3/10 new iterations were used and the Nov 5 deadline has not passed.')
report = {
    'id': event_id, 'task': 'T005', 'status': 'SKIPPED', 'at': at,
    'goal_link': 'criterion 2', 'decision': 'skip-after-v3-plateau', 'reason': reason,
    'kind': 'eligibility-decision-no-model-run', 'base_commit': before['head'],
    'instruction_sources': ['AGENTS.md', 'research/lifemate/codex-mega-prompt-v3.md sections 1.3 and 7.2', '.codex-orchestrator/GOAL.md criterion 2'],
    'eligibility': {'rounds_below_limit': p2['new_iterations'] < p2['max_iterations'],
                    'before_deadline': at < p2['deadline'], 'plateau_not_reached': not p2['plateau_reached'],
                    'permitted': False, 'new_iterations': p2['new_iterations'],
                    'max_iterations': p2['max_iterations'], 'consecutive_discards': p2['consecutive_discards'],
                    'deadline': p2['deadline'], 'latency_runs_used': state['native_latency_followup']['started_experiments'],
                    'max_latency_runs': state['native_latency_followup']['max_experiments']},
    'discard_evidence': [{k: r.get(k) for k in ['id', 'decision', 'summary', 'reason']} for r in discards],
    'best': state['best'], 'p2_stop': state['p2_stop'],
    'e9_implementation': {'commit': '3082316b1b74a1253f1d2b2d15b33aa5852dcdd1',
                          'report': 'research/lifemate/e9-ask-policy-integration-01.json',
                          'flag': '--ask-policy-fix', 'default': False},
    'execution': {'model_jobs_launched': 0, 'smoke_samples': 0, 'full_samples': 0,
                  'evaluation': 'not run: no E9 inference permitted',
                  'bootstrap': 'not run: no E9 candidate outputs',
                  'check_gates_v3': 'not run for E9: eligibility skip is not a scored candidate or a failed gate',
                  'quality_decision': 'unmeasured; no claim that E9 improves or worsens quality'},
    'job_observation': {'owner': 'T008', 'id': 'G1-control-dev-B-gold-01',
                        'supervisor_pid': 44118, 'worker_pid': 44121,
                        'start': '2026-11-02T19:37:59+07:00',
                        'initial_pid_command_start_match': True,
                        'latest': state['last_job'], 'latest_pids_absent': True,
                        'output_rows': 80, 'scored_by_T005': False,
                        'source_remains_frozen_through_G1_pair': True},
    'budgets': {'dev_b_uses': state['dev_b_uses'], 'validation_uses': state['validation_uses'],
                'additional_dev_b_uses': 0, 'additional_validation_uses': 0,
                'additional_p2_iterations': 0, 'additional_latency_runs': 0},
    'verification': {'full_unittest': {'tests': 225, 'skips': 0, 'result': 'PASS', 'log': str(v / 'unittest.log')},
                     'ruff_lint': 'PASS', 'ruff_format': 'PASS (106 files)',
                     'protected_files': len(before['protected_sha256']), 'evidence': str(v),
                     'acceptance': str(v / 'acceptance.json')},
    'next_owner': 'T008 owns G1 evaluation and reserved C1 candidate; T005 is DONE via the limits-based skip branch.',
}
atomic_write(report_path, report)
append_experiment('research/lifemate/experiments.jsonl', {
    'id': event_id, 'partition': 'dev-A', 'commit': before['head'], 'at': at,
    'kind': 'experiment-skip-no-run', 'task': 'T005', 'goal_link': 'criterion 2',
    'decision': report['decision'], 'reason': reason, 'summary': str(report_path),
    'samples': 0, 'model_launched': False, 'new_iterations': 3, 'consecutive_discards': 3,
    'dev_b_uses': state['dev_b_uses'], 'validation_uses': state['validation_uses'],
    'additional_heldout_uses': 0, 'best': 'C1', 'evidence': str(v),
})
def update(old):
    assert old['p2_v3'] == p2
    old['t005_verification'] = {'status': 'DONE', 'at': at, 'decision': report['decision'],
        'reason': reason, 'report': str(report_path), 'evidence': str(v),
        'acceptance': str(v / 'acceptance.json'), 'journal_id': event_id,
        'model_launched': False, 'samples': 0, 'tests': 225, 'ruff': 'PASS',
        'commit': None, 'pushed': False}
    old['completed_steps'].append(event_id)
    old['next_step'] = ('T005 DONE: E9 skipped after v3 P2 plateau, C1 frozen. T008 owns the completed '
        'G1 control (80 rows, exit0) and reserved C1 candidate: verify identity/provenance and finish the '
        'existing pair without another charge. Source remains frozen through BOTH members. No E9 relaunch.')
    return old
update_state('outputs/autopilot-state.json', update)
hp = Path('research/lifemate/HANDOFF.md')
h = hp.read_text()
h = h.replace(h.splitlines()[0], f'# HANDOFF — cập nhật {at}, RUNNING', 1)
h = h.replace('T008 G1 baseline RUNNING:supervisor44118/worker44121,start2026-11-02T19:37:59+07:00;PID+command+start match.',
              'T008 G1 baseline process COMPLETE:supervisor44118/worker44121,start19:37:59,end19:52:55 VN,exit0;PIDs absent.')
h = h.replace('current counts9/80,chưa chấm.', '80/80 rows,chưa chấm;T008 sở hữu evaluate+candidate,queue status chờ T008 reconcile.')
marker = '## Bước vừa xong\n'
h = h.replace(marker, marker + 'T005 DONE:skip E9 smoke10/full152 theo v3§1.3/7.2;L1/E2n/E3n=3 discard,plateau đã freeze C1.\n'
    'Report e9-dev-a-skip-01.json;journal T005-E9-skip-01;không inference/eval/bootstrap/gate mới,không claim quality.\n'
    '225 unittest/no skips,Ruff lint+format PASS106 files;evidence .codex-orchestrator/verification/T005-e9-skip-01/.\n')
h = h.replace('Da bo qua vi vuot gioi han: thêm P2 E9/E10 inference sau3 discard liên tiếp;freeze C1 và chuyển existing G1/P3/P4.',
              'Da bo qua vi vuot gioi han: T005/E9 smoke+full inference sau3 discard liên tiếp(v3§7.2);P2 vẫn3/10,latency1/4;freeze C1.\n'
              'T007/E10 inference cũng không đủ điều kiện vì plateau;existing G1/P3/P4 tiếp tục,không duplicate task.')
assert len(h.splitlines()) <= 150
tmp = hp.with_name('.HANDOFF.T005.tmp')
with tmp.open('w') as f:
    f.write(h)
    f.flush()
    os.fsync(f.fileno())
os.replace(tmp, hp)
print(json.dumps({'report': str(report_path), 'journal_id': event_id, 'state': 'T005 DONE, push pending',
                  'handoff_lines': len(h.splitlines()), 'model_launched': False}))
