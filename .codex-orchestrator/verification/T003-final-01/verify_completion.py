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

base = Path('.codex-orchestrator/verification/T003-final-01')
prior = Path('.codex-orchestrator/verification/T003-e3n-01')
read = lambda p: json.loads(Path(p).read_text())
plan = read('research/lifemate/e3n-experiment-plan.json')
meta = read('outputs/e3n-dev-a-gold-01.run.json')
control = read('outputs/e1-native-dev-a-gold-01.run.json')
old = read(prior / 'run-at-launch.json')
state = read('outputs/autopilot-state.json')
job = read(prior / 'full-job.json')
checks = {}

def check(name, value):
    checks[name] = bool(value)
    assert value, name

def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

identities = {str(pid): process_identity(pid) for pid in (job['pid'], job['worker_pid'])}
check('original_supervisor_worker_absent', all(v is None for v in identities.values()))
check('job_success', state['last_job']['id'] == 'E3n-dev-A-gold-01' and state['last_job']['returncode'] == 0)
check('no_running_jobs', not state['running_jobs'])
check('run_complete', meta['status'] == 'complete' and meta['samples'] == 152)
fields = ['config','commit','source_sha256','dataset_sha256','manifest_sha256','selection_sha256','models','transcripts_sha256','mode','samples','created_at','working_tree_dirty','deadline_note','resume_note','resumed_at']
check('same_launch_provenance', all(meta[k] == old[k] for k in fields))
check('data_hashes_unchanged', all(sha(p) == digest for p, digest in plan['data_sha256'].items()))
check('model_hashes_unchanged', all(sha(Path(meta['config']['model']) / p) == digest for p, digest in plan['model_sha256'].items()))
check('dataset_hash_unchanged', sha(Path(meta['config']['root']) / 'train/train.jsonl') == meta['dataset_sha256'])
check('source_matches_plan', {Path(p).name: h for p,h in plan['source_sha256'].items()} == meta['source_sha256'])
check('source_matches_inference_commit', all(hashlib.sha256(subprocess.check_output(['git','show',plan['inference_source_commit']+':'+p])).hexdigest() == h for p,h in plan['source_sha256'].items()))
check('live_source_unchanged', all(sha(p) == h for p,h in plan['source_sha256'].items()))
check('snapshot_source_unchanged', all(sha(Path(plan['source_snapshot']) / p) == h for p,h in meta['source_sha256'].items()))
identity = {'cmd': [x for x in job['cmd'] if x != '--resume'], 'source': plan['source_sha256']}
fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
check('reservation_matches_provenance', state['reserved_runs'][job['id']]['fingerprint'] == fingerprint)
check('full_command_has_resume', '--resume' in job['cmd'] and job['cmd'] == plan['commands']['full'])
check('control_metadata_unchanged', sha('outputs/e1-native-dev-a-gold-01.run.json') == plan['control_run_sha256'])
check('control_metrics_unchanged', sha('outputs/e1-native-dev-a-gold-01.metrics.json') == plan['control_metrics_sha256'])
check('same_control_selection_data_models', all(meta[k] == control[k] for k in ['dataset_sha256','manifest_sha256','selection_sha256','models','transcripts_sha256','mode','samples']))
control_config = {k: False for k in ('ask_continues','recheck_empty_done','compact_tool_spec','normalize_arguments','ask_policy_fix')}
control_config.update(control['config'])
changed = {k for k in meta['config'].keys() | control_config.keys() if meta['config'].get(k) != control_config.get(k)}
check('one_factor_vs_control', changed == {'recheck_empty_done','output'})
ids = [r['id'] for r in select_rows(Path(meta['config']['root']), 'train', meta['config']['manifest'], 'dev-A')]
check('selection_matches_152', len(ids) == len(set(ids)) == 152 and hashlib.sha256('\n'.join(ids).encode()).hexdigest() == meta['selection_sha256'])
artifacts = {}
activations = {}
for name in ['e1-native','e3n']:
    prefix = 'outputs/' + name + '-dev-a-gold-01'
    preds = read_prefix(prefix + '.jsonl', ids, prediction=True)
    traces = read_prefix(prefix + '.traces.jsonl', ids)
    check(name + '_152_paired_records', len(preds) == len(traces) == 152)
    check(name + '_trace_calls_match_predictions', all([event['executed'] for event in t['trace'] if 'executed' in event] == p['tool_calls'] and t['executed_call_count'] == len(p['tool_calls']) for p,t in zip(preds,traces)))
    for suffix in ['.jsonl','.traces.jsonl']:
        p = Path(prefix+suffix)
        data = p.read_bytes()
        check(name + suffix + '_complete_lines', len(data.splitlines()) == 152 and data.endswith(b'\n'))
        artifacts[str(p)] = {'bytes':len(data),'sha256':sha(p),'samples':152}
    counts = [sum(e.get('empty_done_rechecked') is True for e in t['trace']) for t in traces]
    activations[name] = {'samples':len(traces),'activated_samples':sum(n>0 for n in counts),'activation_events':sum(counts),'executed_calls':sum(len(p['tool_calls']) for p in preds)}
check('heldout_budgets_unchanged', state['dev_b_uses'] == 1 and state['validation_uses'] == 0)
protected = read(base / 'protected-before.json')
check('protected_files_unchanged', all(sha(p) == v['sha256'] for p,v in protected.items()))
smoke = read('research/lifemate/e3n-smoke-01.json')
check('smoke_already_passed', smoke['decision'] == 'crash-smoke-pass' and smoke['samples'] == 10 and all(smoke[k] == 0 for k in ['timeouts','execution_errors','backend_errors']) and smoke['actual_calls_match'])
check('smoke_artifacts_preserved', all(sha(p) == h for p,h in smoke['provenance'].items()))
report = {'at':now(),'passed':all(checks.values()),'checks':checks,'identities_now':identities,'prior_job':job,'last_job':state['last_job'],'provenance_fields_compared':fields,'reservation_fingerprint':fingerprint,'paired_samples':152,'artifacts':artifacts,'activation':activations,'source_note':'All 13 inference source files match the launch plan, saved snapshot, inference commit and current source. Only recheck_empty_done is enabled relative to C1.'}
atomic_write(base / 'completion-verification.json', report)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'paired_samples':152,'activation':activations}))
