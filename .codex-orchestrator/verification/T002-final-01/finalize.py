import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import append_experiment, atomic_write, now, update_state
from lifemate.run_io import atomic_bytes

base = Path('.codex-orchestrator/verification/T002-final-01')
read = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
report = read('outputs/e2n-vs-c1-dev-a-diagnosis-01.json')
gate = read('research/lifemate/e2n-dev-a-gate-01.json')
verified = read(base / 'completion-verification.json')
meta = read('outputs/e2n-dev-a-gold-01.run.json')
plan = read('research/lifemate/e2n-experiment-plan.json')
pre = read('.codex-orchestrator/verification/T002-resume-01/preflight.json')
state_before = read(base / 'state-before.json')
at = now()
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
summary_path = Path('research/lifemate/e2n-ask-continues-dev-a-summary.json')
assert not summary_path.exists()
assert verified['passed'] and report['paired']['samples'] == 152
assert report['paired']['bootstrap_repeats'] == 1000 and report['paired']['seed'] == 2026
assert gate['rule_version'] == 'v3' and gate['passed'] is False and gate['checks']['gain'] is False
assert 'Ran 211 tests' in (base / 'unittest.log').read_text() and (base / 'unittest.log').read_text().rstrip().endswith('OK')
assert (base / 'ruff-check.log').read_text().strip() == 'All checks passed!'
assert '105 files already formatted' in (base / 'ruff-format.log').read_text()
reason = 'Discard under v3 section3.2 step6: no score gain (delta0, CI95[0,0], all152 paired scores equal). Empty guard and relative latency pass; ask_continues fires0 times. Keep C1 and leave the flag OFF.'
artifacts = {**verified['artifacts'], **{p: {'sha256': sha(p)} for p in ['outputs/e2n-dev-a-gold-01.run.json', 'outputs/e2n-dev-a-gold-01.metrics.json', 'outputs/e2n-vs-c1-dev-a-diagnosis-01.json', 'research/lifemate/e2n-dev-a-gate-01.json']}}
summary = {
    'kind': 'Full dev-A gold TRAIN PROXY comparison; not official scorer or competition score',
    'run_id': 'E2n-dev-A-gold-01', 'at': at, 'partition': 'dev-A',
    'factor': 'ask_continues only on native C1',
    'control': report['runs'][0], 'candidate': report['runs'][1],
    'paired': report['paired'], 'activation': verified['activation'],
    'activation_definition': 'Trace events with ask_continued == true; activated_samples counts traces containing at least one such event. Executed ask calls are counted separately from saved actual calls.',
    'gate': gate, 'decision': 'discard', 'reason': reason, 'kept': False,
    'best_after': 'C1', 'flag_default_after': False,
    'p2_v3_after': {'new_iterations': 2, 'max_iterations': 10, 'consecutive_discards': 2, 'plateau_threshold': 3, 'plateau_reached': False, 'latency_runs': 1, 'max_latency_runs': 4},
    'heldout': {'dev_b_uses': 1, 'validation_uses': 0, 'new_uses': 0},
    'completion': {'samples': 152, 'paired_traces': 152, 'original_87_bytes_preserved': True, 'provenance_fields_identical': True, 'resume_repairs': [], 'integrity_checks_passed': len(verified['checks']), 'supervisor_pid': 9057, 'worker_pid': 9058, 'started': verified['prior_job']['started'], 'ended': verified['last_job']['ended'], 'returncode': 0},
    'config': meta['config'],
    'provenance': {'original_inference_commit': meta['commit'], 'resume_commit': pre['commit'], 'analysis_commit': commit, 'source_sha256': meta['source_sha256'], 'source_note': verified['source_note'], 'dataset_sha256': meta['dataset_sha256'], 'manifest_sha256': meta['manifest_sha256'], 'selection_sha256': meta['selection_sha256'], 'splits_sha256': pre['data_hashes']['outputs/splits.json'], 'models': meta['models'], 'llm_model': plan['model'], 'model_sha256': pre['model_hashes'], 'reservation_fingerprint': verified['reservation_fingerprint']},
    'artifacts': artifacts,
    'evidence_directory': str(base), 'commands': str(base / 'commands.txt'),
    'tests': {'unittest': 211, 'skips': 0, 'ruff_lint': 'pass', 'ruff_format': 'pass', 'formatted_files': 105, 'note': 'One subprocess ResourceWarning occurred; all tests completed OK. Synthetic tests are not quality evidence.'},
    'measured': ['All 152 effective paired scores equal; CI95[0,0] from 1000 bootstrap resamples, seed2026.', 'Candidate8 vs control9 recorded timeouts; P9530.0123s vs30.0214s.', 'Candidate and control have0 continuation activations and0 executed ask calls.', 'Empty full-score7/11 and dev-A-rare22.8/100 unchanged.'],
    'interpretation': 'No observed benefit from ask_continues on this native run. Since the branch never fired, small timing/state differences do not demonstrate a benefit from continuation.',
    'limitations': ['Gold-transcript train-proxy evaluation only; audio and official scorer quality remain unmeasured.', 'Latency is measured on the Mac using MLX; it is not CUDA/A30 evidence and does not pass G5.', 'Zero activations does not establish whether the branch helps when ask is generated.'],
    'next_task': 'T003 E3n (existing queue item), subject to one model slot, smoke/provenance checks, budget and plateau. No new job launched by T002.'
}
atomic_write(summary_path, summary)
entry = {'id': 'E2n-dev-A-gold-01', 'at': at, 'partition': 'dev-A', 'commit': commit, 'original_inference_commit': meta['commit'], 'resume_commit': pre['commit'], 'controller': 'native', 'flags': ['--ask-continues'], 'factor': summary['factor'], 'control': 'C1', 'mode': meta['mode'], 'samples': 152, 'score': report['runs'][1]['score'], 'delta_points': report['paired']['delta_points'], 'ci95': report['paired']['ci95'], 'bootstrap_repeats': 1000, 'bootstrap_seed': 2026, 'timeouts': report['runs'][1]['timeouts'], 'p95_seconds': report['runs'][1]['p95_seconds'], 'activation_events': 0, 'activation_samples': 0, 'control_activation_events': 0, 'control_activation_samples': 0, 'gate_passed': False, 'gate_rule': 'v3', 'decision': 'discard', 'reason': reason, 'summary': str(summary_path), 'gate': 'research/lifemate/e2n-dev-a-gate-01.json', 'provenance': summary['provenance'], 'artifacts': artifacts, 'p2_new_iterations': 2, 'consecutive_discards': 2, 'best_after': 'C1', 'dev_b_uses': 1, 'validation_uses': 0, 'new_heldout_uses': 0}
append_experiment('research/lifemate/experiments.jsonl', entry)

def update(state):
    assert state['best'] == state_before['best'] and state['p2_v3'] == state_before['p2_v3']
    assert state['p2_v3']['consecutive_discards'] == 1
    state['p2_v3'].update(consecutive_discards=2, plateau_reached=False, last_decision='E2n discarded; C1 retained', last_decision_at=at)
    state['p2_results']['E2n'] = {'score': summary['candidate']['score'], 'delta_points': 0.0, 'ci95': [0.0, 0.0], 'timeouts': 8, 'p95_seconds': summary['candidate']['p95_seconds'], 'activation_samples': 0, 'activation_events': 0, 'kept': False, 'decision': 'discard', 'reason': reason, 'summary': str(summary_path), 'gate': 'research/lifemate/e2n-dev-a-gate-01.json'}
    state['last_experiment'] = {**state['pending_experiment'], 'status': 'complete', 'decision': 'discard', 'summary': str(summary_path), 'completed_at': at}
    state['pending_experiment'] = None
    for job in state['queue']:
        if job['id'] == 'E2n-dev-A-gold-01':
            job.update(status='complete', decision='discard', completed_at=state['last_job']['ended'], scored_at=at, summary=str(summary_path), gate='research/lifemate/e2n-dev-a-gate-01.json')
    state['progress_snapshot'] = {'at': at, 'jobs': [{'id': 'E2n-dev-A-gold-01', 'completed': 152, 'total': 152, 'status': 'complete-discarded'}]}
    state['next_step'] = 'T002 complete: E2n discarded (delta0, CI[0,0], ask activation0); C1 retained, consecutive discards2. Existing T003 E3n may proceed after smoke/provenance/single-model checks; third consecutive discard freezes P2. No E2n rerun. T004 E9 integration requires rebase over E10.'
    state['completed_steps'].append('T002-E2n-final-score-discard')
    state['tests_passed'] = 211
    state['t002_resume_verification'] = state['t002_verification']
    state['t002_verification'] = {'status': 'evaluated-awaiting-commit-push', 'at': at, 'evidence': str(base), 'report': str(summary_path), 'acceptance': str(base / 'acceptance.json'), 'integrity_checks': len(verified['checks']), 'tests': 211, 'ruff': 'PASS', 'decision': 'discard', 'samples': 152, 'best': 'C1', 'consecutive_discards': 2, 'model_started_this_entry': False, 'new_heldout_uses': 0}
    return state

update_state('outputs/autopilot-state.json', update)
handoff = Path('research/lifemate/HANDOFF.md')
text = handoff.read_text()
text = text.replace(text.splitlines()[0], '# HANDOFF — cập nhật ' + at + ', RUNNING', 1)
text = text.replace('T002 vẫn cần evaluate/bootstrap1000/v3 gate/ask_continued và quyết định;T006 không chấm E2n.', 'T002 đã evaluate/bootstrap1000 seed2026/v3 gate:discard;original87 bytes+provenance giữ nguyên,152 trace pairs khớp.')
text = text.replace('Không relaunch E2n;best C1 và ngân sách/discards chưa đổi;không suy quality từ completion.', 'Không relaunch E2n;best C1 giữ nguyên,discards2;P2 mới2/10,latency1/4,dev-B1/6,validation0/2.')
text = text.replace('## Bước vừa xong\n', '## Bước vừa xong\nT002 E2n:score29.0883458647,delta0,CI95[0,0],paired152 equal;ask_continued0 events/0 samples (C1 cũng0).\nTimeout8 so C1=9;P9530.0123s so30.0214s;empty7/11 và rare22.8 giữ nguyên;v3 gain FAIL,latency PASS.\nDiscard theo v3§3.2.6,flag OFF,C1 giữ;consecutive discards1→2,plateau3 chưa tới;không suy CUDA/audio.\nSummary e2n-ask-continues-dev-a-summary.json;gate e2n-dev-a-gate-01.json;journal E2n-dev-A-gold-01 appended.\n29 integrity checks;211 unittest/no skips+Ruff PASS;evidence .codex-orchestrator/verification/T002-final-01/.\nT002 commit/push và acceptance ở state.t002_verification + .codex-orchestrator/handoffs/T002.md.\n', 1)
text = text.replace('Queue orchestrator: T001 DONE; T002 E2n WAITING detached → T003 E3n; T004/006 policy CPU, T008 G1.', 'Queue orchestrator: T001/T002/T006 DONE;T003 E3n tiếp theo;T004 E9 rebase;T008 G1;queue.json chỉ đọc.')
text = text.replace('Hôm nay02/11 VN:A0/CUDA prep/L1 xong;T002 resume E2n từ87 cùng provenance theo GOAL§0.', 'Hôm nay02/11 VN:A0/CUDA prep/L1/E2n xong;E2n discard,C1 giữ;T003 E3n theo queue.')
text = text.replace('State: E2n complete,await T002 scoring;E3n/P4 ASR planned,chỉ khởi khi slot trống+đủ điều kiện.', 'State: E2n complete/discarded;E3n/P4 ASR planned,chỉ khởi khi slot trống+đủ điều kiện.')
text = text.replace('L-analysis/L1 đã chấm/discard,không chạy lại;E2n chưa quyết định;consecutive discards1;P2 mới2/10.', 'L1/E2n đã chấm/discard,không chạy lại;consecutive discards2;P2 mới2/10;thêm1 discard thì freeze best.')
text = text.replace('Sau L-run đủ điều kiện:E2n ask-continues, E3n recheck-empty-done trên best native.', 'T003:E3n recheck-empty-done trên C1;smoke10+freeze provenance trước full152,không launch trong T002.')
text = text.replace('Dev-B1/6 (G0 replay),validation0/2; P2 cũ3, v3 mới2/10 (E2n reserved); latency1/4; consecutive discards1.', 'Dev-B1/6 (G0 replay),validation0/2;P2 cũ3,v3 mới2/10 (L1/E2n complete);latency1/4;consecutive discards2.')
assert len(text.splitlines()) <= 150, len(text.splitlines())
atomic_bytes(handoff, text.encode())
print(json.dumps({'summary': str(summary_path), 'journal_id': entry['id'], 'decision': 'discard', 'best': 'C1', 'consecutive_discards': 2, 'handoff_lines': len(text.splitlines())}))
