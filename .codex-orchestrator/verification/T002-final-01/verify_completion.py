import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path('scripts').resolve()))
from autopilot_state import atomic_write, now
from launch_job import process_identity
from lifemate.data import select_rows
from lifemate.run_io import read_prefix

base = Path('.codex-orchestrator/verification/T002-final-01')
prior = Path('.codex-orchestrator/verification/T002-resume-01')
read = lambda p: json.loads(Path(p).read_text())
pre = read(prior / 'preflight.json')
old = read(prior / 'run-before.json')
meta = read('outputs/e2n-dev-a-gold-01.run.json')
control = read('outputs/e1-native-dev-a-gold-01.run.json')
state = read('outputs/autopilot-state.json')
plan = read('research/lifemate/e2n-experiment-plan.json')
checks = {}

def check(name, value):
    checks[name] = bool(value)
    assert value, name

def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

identities = {str(pid): process_identity(pid) for pid in (9057, 9058)}
check('original_supervisor_worker_absent', all(v is None for v in identities.values()))
check('job_success', state['last_job']['id'] == 'E2n-dev-A-gold-01' and state['last_job']['returncode'] == 0)
check('no_running_jobs', not state['running_jobs'])
check('run_complete', meta['status'] == 'complete' and meta['samples'] == 152)
fields = ['config', 'commit', 'source_sha256', 'dataset_sha256', 'manifest_sha256', 'selection_sha256', 'models', 'transcripts_sha256', 'mode', 'samples', 'created_at', 'working_tree_dirty', 'deadline_note', 'resume_note']
check('same_original_provenance', all(meta[k] == old[k] for k in fields))
check('resume_history_preserved', meta['resumed_at'][:-1] == old['resumed_at'])
check('resume_from_87_without_repairs', meta['resumed_at'][-1]['completed_samples'] == 87 and meta['resumed_at'][-1]['repairs'] == [])
check('reservation_unchanged', state['reserved_runs']['E2n-dev-A-gold-01']['fingerprint'] == pre['reservation_fingerprint'])
check('data_hashes_unchanged', all(sha(p) == digest for p, digest in pre['data_hashes'].items()))
check('model_hashes_unchanged', all(sha(Path(meta['config']['model']) / p) == digest for p, digest in pre['model_hashes'].items()))
check('dataset_hash_unchanged', sha(Path(meta['config']['root']) / 'train/train.jsonl') == meta['dataset_sha256'])
check('source_matches_resume_commit', all(hashlib.sha256(subprocess.check_output(['git', 'show', pre['commit'] + ':' + p])).hexdigest() == digest for p, digest in pre['source_hashes'].items()))
check('evaluation_source_unchanged', all(sha('src/lifemate/' + p) == meta['source_sha256'][p] for p in ['evaluate.py', 'data.py', 'run_io.py']))
check('control_metadata_unchanged', sha('outputs/e1-native-dev-a-gold-01.run.json') == plan['control_run_sha256'])
check('same_control_selection_data_models', all(meta[k] == control[k] for k in ['dataset_sha256', 'manifest_sha256', 'selection_sha256', 'models', 'transcripts_sha256', 'mode', 'samples']))
control_config = {'ask_continues': False, 'recheck_empty_done': False, 'compact_tool_spec': False, **control['config']}
changed = {k for k in meta['config'].keys() | control_config.keys() if meta['config'].get(k) != control_config.get(k)}
check('one_factor_vs_control', changed == {'ask_continues', 'output'})
ids = [r['id'] for r in select_rows(Path(meta['config']['root']), 'train', meta['config']['manifest'], 'dev-A')]
check('selection_matches_152', len(ids) == len(set(ids)) == 152 and hashlib.sha256('\n'.join(ids).encode()).hexdigest() == meta['selection_sha256'])
artifacts = {}
activations = {}
for name in ['e1-native', 'e2n']:
    prefix = 'outputs/' + name + '-dev-a-gold-01'
    preds = read_prefix(prefix + '.jsonl', ids, prediction=True)
    traces = read_prefix(prefix + '.traces.jsonl', ids)
    check(name + '_152_paired_records', len(preds) == len(traces) == 152)
    check(name + '_trace_calls_match_predictions', all([event['executed'] for event in t['trace'] if 'executed' in event] == p['tool_calls'] and t['executed_call_count'] == len(p['tool_calls']) for p, t in zip(preds, traces)))
    for suffix in ['.jsonl', '.traces.jsonl']:
        p = Path(prefix + suffix)
        data = p.read_bytes()
        check(name + suffix + '_complete_lines', len(data.splitlines()) == 152 and data.endswith(b'\n'))
        artifacts[str(p)] = {'bytes': len(data), 'sha256': sha(p), 'samples': 152}
        if name == 'e2n':
            before = pre['artifacts_before'][str(p)]
            check('preserved_original_87' + suffix, hashlib.sha256(data[:before['bytes']]).hexdigest() == before['sha256'])
    counts = [sum(e.get('ask_continued') is True for e in t['trace']) for t in traces]
    activations[name] = {'samples': len(traces), 'activated_samples': sum(n > 0 for n in counts), 'activation_events': sum(counts), 'executed_ask_calls': sum(c['name'] == 'sys.ask_missing_info' for p in preds for c in p['tool_calls'])}
check('heldout_budgets_unchanged', state['dev_b_uses'] == 1 and state['validation_uses'] == 0)
check('orchestrator_queue_untouched', sha('.codex-orchestrator/queue.json') == (base / 'queue.sha256.before').read_text().strip())
report = {'at': now(), 'passed': all(checks.values()), 'checks': checks, 'identities_now': identities, 'prior_job': read('research/lifemate/e2n-resume-t002-01.json')['job'], 'last_job': state['last_job'], 'provenance_fields_compared': fields, 'reservation_fingerprint': pre['reservation_fingerprint'], 'preserved_original_records': 87, 'paired_samples': 152, 'artifacts': artifacts, 'activation': activations, 'source_note': 'Inference source stayed immutable until completion. Later T006 source edits are not part of this run; original source is verified against the resume commit.'}
atomic_write(base / 'completion-verification.json', report)
print(json.dumps({'passed': report['passed'], 'checks': len(checks), 'paired_samples': 152, 'original_87_preserved': True, 'activation': activations}))
