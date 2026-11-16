import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now
from launch_job import process_identity
from reserve_g1_pair import command_fingerprint
from lifemate.data import select_rows
from lifemate.run_io import read_prefix

V = Path('.codex-orchestrator/verification/T008-candidate-01')
load = lambda p: json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()

s = load('outputs/autopilot-state.json')
plan = load('research/lifemate/g1-confirmation-plan-01.json')
launch = load('research/lifemate/g1-control-launch-01.json')
run = load('outputs/g1-control-dev-b-gold-01.run.json')
job = launch['job']
checks = {}
def check(name, condition):
    checks[name] = bool(condition)
    assert condition, name

check('branch', subprocess.check_output(['git','branch','--show-current'],text=True).strip() == 'codex/lifemate-autopilot')
check('clean_worktree', not subprocess.check_output(['git','status','--porcelain'],text=True).strip())
check('not_paused', s['status'] == 'running' and not s['user_paused'] and not Path('.codex-orchestrator/STOP').exists())
check('old_pids_absent', all(process_identity(job[k]) is None for k in ['pid','worker_pid']))
check('complete_success', s['last_job']['id'] == job['id'] and s['last_job']['returncode'] == 0 and run['status'] == 'complete')
check('model_slot_empty', not s['running_jobs'])
processes = subprocess.check_output(['ps','-axo','pid,ppid,lstart,command'],text=True)
(V/'processes-before.txt').write_text(processes)
tokens = ['lifemate.cli infer','scripts/launch_job.py','scripts/detach_job.py','scripts/transcribe_training.py','mlx_lm.lora']
check('no_unrecorded_model_job', not any(any(t in line for t in tokens) for line in processes.splitlines()))
check('budget', s['dev_b_uses'] == 2 and s['validation_uses'] == 0)
check('p2_best_frozen', s['p2_v3']['frozen'] and s['best']['id'] == 'C1' and s['best']['flags'] == [])
check('launch_metadata_unchanged', all(run[k] == v for k,v in launch['run_provenance'].items()))
check('source_plan', run['source_sha256'] == {Path(p).name:h for p,h in plan['source_sha256'].items()})
check('source_live', all(sha(p) == h for p,h in plan['source_sha256'].items()))
check('source_snapshot', all(sha(Path(plan['source_snapshot']) / p) == h for p,h in run['source_sha256'].items()))
check('source_commit', all(hashlib.sha256(subprocess.check_output(['git','show',run['commit']+':'+p])).hexdigest() == h for p,h in plan['source_sha256'].items()))
check('model_hashes', all(sha(Path(run['config']['model'])/p) == h for p,h in plan['model_sha256'].items()))
check('dataset_hash', sha(Path(run['config']['root'])/'train/train.jsonl') == run['dataset_sha256'] == plan['data_sha256']['dataset'])
check('manifest_hash', sha('outputs/dev-ab.json') == run['manifest_sha256'] == plan['data_sha256']['manifest'])
check('split_hash', sha('outputs/splits.json') == s['original_manifest_sha256'] == plan['data_sha256']['splits'])
check('same_command', job['cmd'] == plan['members']['control']['command'] and '--resume' in job['cmd'])
check('both_reservations_match', all(command_fingerprint(m['command']) == s['reserved_runs'][m['id']]['fingerprint'] == plan['reservation_fingerprints'][role] for role,m in plan['members'].items()))
check('candidate_never_started', not any(Path('outputs').glob('g1-c1-dev-b-gold-01*')))
events = [json.loads(l) for l in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
check('pair_and_member_reservations_journaled_once', all(sum(e['id'] == x+'-reservation' for e in events) == 1 for x in [plan['pair_id'],*[m['id'] for m in plan['members'].values()]]))
check('control_not_yet_journaled', not any(e['id'] == job['id'] for e in events))
ids = [r['id'] for r in select_rows(Path(run['config']['root']), 'train', run['config']['manifest'], 'dev-B')]
check('80_pinned_ids', len(ids) == len(set(ids)) == run['samples'] == 80 and hashlib.sha256('\n'.join(ids).encode()).hexdigest() == run['selection_sha256'] == plan['data_sha256']['ordered_selection'])
preds = read_prefix(job['output'],ids,prediction=True)
traces = read_prefix('outputs/g1-control-dev-b-gold-01.traces.jsonl',ids)
check('80_paired_records', len(preds) == len(traces) == 80)
check('actual_calls_preserved', all([e['executed'] for e in t['trace'] if 'executed' in e] == p['tool_calls'] and t['executed_call_count'] == len(p['tool_calls']) for p,t in zip(preds,traces)))
artifacts = {}
for suffix in ['jsonl','traces.jsonl','run.json']:
    p = Path('outputs/g1-control-dev-b-gold-01.'+suffix)
    if suffix != 'run.json':
        check('complete_lines_'+suffix, len(p.read_bytes().splitlines()) == 80 and p.read_bytes().endswith(b'\n'))
    artifacts[str(p)] = {'sha256':sha(p),'bytes':p.stat().st_size}
before = {'at':now(),'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'protected':{p:sha(p) for p in ['outputs/splits.json','.codex-orchestrator/queue.json','research/lifemate/codex-cli-resume-prompt.md']},'journal_bytes':Path('research/lifemate/experiments.jsonl').stat().st_size,'journal_sha256':sha('research/lifemate/experiments.jsonl')}
atomic_write(V/'before.json',before)
atomic_write(V/'state-before.json',s)
(V/'HANDOFF-before.md').write_text(Path('research/lifemate/HANDOFF.md').read_text())
report = {'at':now(),'passed':all(checks.values()),'checks':checks,'samples':80,'executed_calls':sum(len(p['tool_calls']) for p in preds),'artifacts':artifacts,'job':job,'last_job':s['last_job']}
atomic_write(V/'control-integrity.json',report)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'samples':80,'executed_calls':report['executed_calls']}))
