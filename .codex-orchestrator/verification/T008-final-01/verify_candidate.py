import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now
from launch_job import process_identity
from lifemate.data import select_rows
from lifemate.run_io import read_prefix

V = Path('.codex-orchestrator/verification/T008-final-01')
load = lambda p: json.loads(Path(p).read_text())
def sha(p):
    with Path(p).open('rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()
checks = {}
def check(name, condition):
    checks[name] = bool(condition)
    assert condition, name
s = load('outputs/autopilot-state.json')
plan = load('research/lifemate/g1-confirmation-plan-01.json')
launch = load('research/lifemate/g1-c1-launch-01.json')
run = load('outputs/g1-c1-dev-b-gold-01.run.json')
control = load('outputs/g1-control-dev-b-gold-01.run.json')
job = launch['job']
check('branch', subprocess.check_output(['git','branch','--show-current'],text=True).strip() == 'codex/lifemate-autopilot')
check('clean_worktree', not subprocess.check_output(['git','status','--porcelain'],text=True).strip())
check('not_paused', s['status'] == 'running' and not s['user_paused'] and not Path('.codex-orchestrator/STOP').exists())
check('candidate_pids_absent', all(process_identity(job[k]) is None for k in ['pid','worker_pid']))
lines=Path('outputs/logs/g1-c1-dev-b-gold-01-supervisor.log').read_text().splitlines()
check('candidate_complete_success', run['status'] == 'complete' and json.loads(lines[-1]) == {'finished':job['id'],'returncode':0})
check('budget', s['dev_b_uses'] == 2 and s['validation_uses'] == 0)
check('pair_one_charge', s['g1_pairs'][plan['pair_id']]['charged_uses'] == 1)
check('p2_best_frozen', s['p2_v3']['frozen'] and s['best']['id'] == 'C1' and s['best']['flags'] == [])
check('launch_metadata_unchanged', all(run[k] == v for k,v in launch['run_provenance'].items()))
check('source_plan', run['source_sha256'] == {Path(p).name:h for p,h in plan['source_sha256'].items()})
check('source_snapshot', all(sha(Path(plan['source_snapshot'])/p)==h for p,h in run['source_sha256'].items()))
check('source_commit', all(hashlib.sha256(subprocess.check_output(['git','show',run['commit']+':'+p])).hexdigest()==h for p,h in plan['source_sha256'].items()))
check('same_source_as_control', run['source_sha256'] == control['source_sha256'])
check('same_data_and_model', all(run[k] == control[k] for k in ['models','dataset_sha256','selection_sha256','manifest_sha256','mode','samples']))
check('one_factor_controller_only', {k:v for k,v in run['config'].items() if k not in ['controller','output']} == {k:v for k,v in control['config'].items() if k not in ['controller','output']} and run['config']['controller']=='native' and control['config']['controller']=='baseline')
check('model_hashes', all(sha(Path(run['config']['model'])/p)==h for p,h in plan['model_sha256'].items()))
check('dataset_hash', sha(Path(run['config']['root'])/'train/train.jsonl')==run['dataset_sha256']==plan['data_sha256']['dataset'])
check('manifest_hash', sha('outputs/dev-ab.json')==run['manifest_sha256']==plan['data_sha256']['manifest'])
check('split_hash', sha('outputs/splits.json')==s['original_manifest_sha256']==plan['data_sha256']['splits'])
check('same_command', job['cmd']==plan['members']['candidate']['command'] and '--resume' in job['cmd'])
for role,m in plan['members'].items():
    identity={'cmd':[x for x in m['command'] if x!='--resume'],'source':plan['source_sha256']}
    fp=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    check(role+'_original_fingerprint',fp==s['reserved_runs'][m['id']]['fingerprint']==plan['reservation_fingerprints'][role])
events=[json.loads(l) for l in Path('research/lifemate/experiments.jsonl').read_text().splitlines()]
check('reservations_journaled_once',all(sum(e['id']==x+'-reservation' for e in events)==1 for x in [plan['pair_id'],*[m['id'] for m in plan['members'].values()]]))
check('launches_journaled_once', all(sum(e['id']==m['id']+'-launch-01' for e in events)==1 for m in plan['members'].values()))
check('control_completed_aggregate_once',sum(e['id']==plan['members']['control']['id'] for e in events)==1)
check('candidate_not_yet_journaled',not any(e['id']==job['id'] for e in events))
check('candidate_not_yet_scored',not Path('outputs/g1-c1-dev-b-gold-01.metrics.json').exists())
check('control_artifacts_unchanged',all(sha(p)==a['sha256'] for p,a in load('research/lifemate/g1-control-dev-b-gold-summary-02.json')['artifacts'].items()))
ids=[r['id'] for r in select_rows(Path(run['config']['root']),'train',run['config']['manifest'],'dev-B')]
check('80_pinned_ids',len(ids)==len(set(ids))==run['samples']==80 and hashlib.sha256(chr(10).join(ids).encode()).hexdigest()==run['selection_sha256'])
preds=read_prefix(job['output'],ids,prediction=True)
traces=read_prefix('outputs/g1-c1-dev-b-gold-01.traces.jsonl',ids)
check('80_paired_records',len(preds)==len(traces)==80)
check('actual_calls_preserved',all([e['executed'] for e in t['trace'] if 'executed' in e]==p['tool_calls'] and t['executed_call_count']==len(p['tool_calls']) for p,t in zip(preds,traces)))
artifacts={}
for suffix in ['jsonl','traces.jsonl','run.json']:
    p=Path('outputs/g1-c1-dev-b-gold-01.'+suffix)
    if suffix!='run.json':
        check('complete_lines_'+suffix,len(p.read_bytes().splitlines())==80 and p.read_bytes().endswith(bytes([10])))
    artifacts[str(p)]={'sha256':sha(p),'bytes':p.stat().st_size}
processes=subprocess.check_output(['ps','-axo','pid,ppid,lstart,command'],text=True)
(V/'processes-before.txt').write_text(processes)
asr=load('.codex-orchestrator/verification/T009-launch-01/provenance.json')
check('asr_sources_unchanged',all(sha(p)==h for p,h in asr['source_sha256'].items()))
check('dev_a_report_unchanged',sha(plan['dev_a_report'])==plan['dev_a_report_sha256'])
before={'at':now(),'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'protected':{p:sha(p) for p in ['outputs/splits.json','.codex-orchestrator/queue.json','research/lifemate/codex-cli-resume-prompt.md']},'journal_bytes':Path('research/lifemate/experiments.jsonl').stat().st_size,'journal_sha256':sha('research/lifemate/experiments.jsonl'),'source_live':{str(p):sha(p) for p in Path('src/lifemate').glob('*.py')}}
atomic_write(V/'before.json',before)
atomic_write(V/'state-before.json',s)
(V/'HANDOFF-before.md').write_text(Path('research/lifemate/HANDOFF.md').read_text())
report={'at':now(),'passed':all(checks.values()),'checks':checks,'samples':80,'executed_calls':sum(len(p['tool_calls']) for p in preds),'artifacts':artifacts,'job':job,'source_snapshot':plan['source_snapshot'],'evaluation_source_policy':'Evaluate using pinned G1 snapshot; live T006 changes postdate completed inference. ASR live source remains immutable.'}
atomic_write(V/'candidate-integrity.json',report)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'samples':80,'executed_calls':report['executed_calls'],'dev_b_uses':s['dev_b_uses'],'running_jobs':[j['id'] for j in s['running_jobs']]}))
