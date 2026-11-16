"""Read existing artifacts; emit aggregate-only preparation evidence, no model work."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def checked_hashes(mapping):
    results = {p: Path(p).is_file() and digest(p) == h for p, h in mapping.items()}
    assert all(results.values()), [p for p, ok in results.items() if not ok]
    return {'verified_files': len(results), 'passed': True}


state = read('outputs/autopilot-state.json')
decision = read('research/lifemate/g1-decision-01.json')
for key in ('dev_a', 'dev_b'):
    assert digest(decision[key]['report']) == decision[key]['sha256']
for path in decision['member_summaries'].values():
    summary = read(path)
    checked_hashes({p: v['sha256'] for p, v in summary['artifacts'].items()})
gate = read('outputs/g1-recheck-v2-gate-01.json')
assert gate == read('research/lifemate/g1-v3-gate-01.json')
confirmation = read(decision['dev_b']['report'])
control, candidate = confirmation['runs']
report = {
    **gate,
    'at': now(),
    'kind': 'CPU gate recheck of existing metrics; no replay, inference, or held-out charge',
    'decision': 'FAIL_G1_RELATIVE_LATENCY',
    'dev_b': {
        'samples': confirmation['paired']['samples'],
        'control_score': control['score'], 'candidate_score': candidate['score'],
        'delta_points': candidate['score'] - control['score'],
        'ci95': confirmation['paired']['ci95'],
        'control_timeouts': control['timeouts'], 'candidate_timeouts': candidate['timeouts'],
        'control_p95_seconds': control['p95_seconds'],
        'candidate_p95_seconds': candidate['p95_seconds'],
        'p95_limit_seconds': control['p95_seconds'] + 1,
        'timeouts_guard_passed': candidate['timeouts'] <= control['timeouts'],
        'p95_guard_passed': candidate['p95_seconds'] <= control['p95_seconds'] + 1,
    },
    'interpretation': 'All v3 section7.3 score checks pass; the dev-B relative latency guard fails both timeout and P95 tests. 28.8943s is the allowed control+1s limit, not the measured control P95 (27.8943s). Orchestrator task PASS only meant the decision was completed.',
    'working_best': 'C1 native, flags OFF, explicit development fallback with latency risk',
    'cli_default': 'baseline; change only after a genuine G1 pass',
    'next': 'Open only the newly authorized L3 and L4 track, each one factor on152 dev-A versus C1. Do not repeat either completed dev-B configuration.',
    'budgets': {'dev_b_uses': state['dev_b_uses'], 'validation_uses': state['validation_uses'], 'additional_uses': 0},
    'command': '.venv-full/bin/python scripts/check_gates.py --report outputs/e1-native-vs-control-01.json --gate G1 --noop-score 7.2368421052631575 --confirmation outputs/g1-baseline-vs-c1-dev-b-01.json --output outputs/g1-recheck-v2-gate-01.json',
    'provenance': {p: digest(p) for p in [decision['dev_a']['report'], decision['dev_b']['report'], 'scripts/check_gates.py', 'research/lifemate/codex-mega-prompt-v3.md', 'outputs/splits.json']},
    'legacy_report_preserved': 'research/lifemate/g1-legacy-gate-01.json',
}
target = Path('research/lifemate/g1-recheck.json')
assert not target.exists()
atomic_write(target, report)

provenance = read('outputs/g2-audio-provenance-01.json')
hash_checks = {k: checked_hashes(provenance[k]) for k in ('source_sha256', 'script_sha256', 'model_sha256', 'data_sha256', 'runtime_sha256')}
run = read('outputs/g2-control-dev-a-audio-01.run.json')
predictions = [json.loads(line) for line in Path('outputs/g2-control-dev-a-audio-01.jsonl').read_text().splitlines()]
traces = [json.loads(line) for line in Path('outputs/g2-control-dev-a-audio-01.traces.jsonl').read_text().splitlines()]
ids = provenance['ordered_ids']
assert len(ids) == len(set(ids)) == 152
assert [p['id'] for p in predictions] == [t['id'] for t in traces] == ids
assert all(len(p['tool_calls']) == t['executed_call_count'] for p, t in zip(predictions, traces))
assert run['status'] == 'complete' and run['completed_at']
assert len(read('outputs/g2-control-dev-a-audio-01.asr.json')) == 534
snapshot_checks = checked_hashes({str(Path('outputs/g2-source-01/lifemate') / k): v for k, v in run['source_sha256'].items()})
g2 = {
    'run_id': 'G2-control-dev-A-audio-01', 'status': 'complete-unscored',
    'predictions': len(predictions), 'traces': len(traces), 'asr_audio_files': 534,
    'actual_calls': sum(t['executed_call_count'] for t in traces),
    'ordered_ids_and_call_counts_match': True, 'completed_at': run['completed_at'],
    'supervisor_pid': 70042, 'worker_pid': 70043, 'started_at': '2026-11-02T22:39:21+07:00',
    'pids_absent': all(subprocess.run(['ps', '-p', str(pid)], capture_output=True, check=False).returncode != 0 for pid in (70042,70043)),
    'last_job_exit': state['last_job'], 'hash_checks': hash_checks, 'snapshot_checks': snapshot_checks,
    'source_snapshot': 'outputs/g2-source-01',
    'next': 'Score/journal existing completed control once; do not resume or rerun. E7 native candidate, E8 slot audit and G2 decision remain pending. Candidate must preserve planned snapshot/provenance.',
    'artifact_hashes': {str(p): digest(p) for p in Path('outputs').glob('g2-control-dev-a-audio-01.*')},
}
assert g2['pids_absent']
g3_paths = ['outputs/p4-g3-gold-audit-01.json', 'outputs/p4-g3-asr-audit-01.json', 'outputs/p4-g3-metadata-parity-01.json', 'outputs/p4-g3-bundle-01/report.json']
g3_reports = {p: read(p) for p in g3_paths}
assert all(d['passed'] for d in g3_reports.values())
bundle = g3_reports['outputs/p4-g3-bundle-01/report.json']
bundle_checks = {k: checked_hashes(bundle[k]) for k in ('files_sha256', 'input_sha256', 'source_sha256')}
asr_preflight = read('.codex-orchestrator/verification/T017-g3-01/preflight.json')
asr_checks = checked_hashes({p: h for p, h in asr_preflight['sha256'].items() if p.startswith('outputs/p4-train-asr-01/')})
g3 = {
    'status': 'artifacts-present-final-gate-unfinished', 'g3_passed': False,
    'train_asr': {'sources': 1080, 'audio_files': 3516, 'hash_check': asr_checks, 'accepted_by_user': True, 'rerun': False},
    'slot_audits': {part: read(f'outputs/p4-g3-slots-{part}-01/summary.json')['counts'] for part in ['train', 'heldout']},
    'asr_variants': {'sources_train': 129, 'sources_train_heldout': 4, 'examples_train': 197, 'examples_train_heldout': 5},
    'gold_asr_causal_audits_passed': True, 'metadata_overlap_matches': 0,
    'rendering': g3_reports['outputs/p4-g3-metadata-parity-01.json']['g1_rendering'],
    'combined_train_total_tokens': bundle['tokens']['train']['combined']['total_tokens'],
    'max_seq_length': bundle['max_seq_length'], 'loader': bundle['loader'],
    'bundle_hash_checks': bundle_checks, 'report_hashes': {p: digest(p) for p in g3_paths},
    'remaining': ['Reconcile stale intermediate remaining fields against final bundle and verify source provenance before training', 'Write final research/lifemate/p4-g3.json, completion journal, state/HANDOFF and tested commit', 'No new ASR/replay/export if existing exact-provenance artifacts suffice'],
}
preflight = {
    'at': now(), 'scope': 'orchestrator v2 preparation only', 'model_jobs_started': 0,
    'git': {'branch': 'codex/lifemate-autopilot', 'base': 'main', 'old_pr_state': 'MERGED', 'old_pr_merged_at': '2026-11-02T16:54:07Z'},
    'g1_report': str(target), 'g2': g2, 'g3': g3,
    'budgets': {'dev_b_uses': state['dev_b_uses'], 'validation_uses': state['validation_uses'], 'p2_rounds': state['p2_v3']['new_iterations'], 'consecutive_discards': state['p2_v3']['consecutive_discards'], 'latency_runs': state['native_latency_followup']['started_experiments']},
    'logging_note': 'One preliminary schema diagnostic printed audio-path keys, not transcript content; subsequent diagnostics use aggregate fields only.',
}
target = Path('research/lifemate/orchestrator-v2-preflight.json')
assert not target.exists()
atomic_write(target, preflight)
print('G1 FAIL: dev-B delta +6.981061; timeouts4>2; P9529.3970>28.8943(control27.8943+1).')
print('G2 control complete152/152, ASR534, provenance and actual calls verified; no resume/rerun.')
print('G3 existing slots/ASR variants/leakage/tokens/render/bundle verified; final gate/report/journal pending.')
print('Budgets unchanged; no model/held-out run. Aggregate reports written.')
