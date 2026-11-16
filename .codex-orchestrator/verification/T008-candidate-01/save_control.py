import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import append_experiment, atomic_write, now, update_state
from diagnose_runs import percentile

V = Path('.codex-orchestrator/verification/T008-candidate-01')
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan = load('research/lifemate/g1-confirmation-plan-01.json')
verified = load(V/'control-integrity.json')
run = load('outputs/g1-control-dev-b-gold-01.run.json')
metrics = load('outputs/g1-control-dev-b-gold-01.metrics.json')
before = load(V/'before.json')
state = load('outputs/autopilot-state.json')
assert verified['passed'] and metrics['samples'] == 80 and metrics['missing_predictions'] == 0
assert state['dev_b_uses'] == 2 and state['validation_uses'] == 0 and not state['running_jobs']
assert 'Ran 225 tests' in (V/'unittest.log').read_text() and (V/'unittest.log').read_text().rstrip().endswith('OK')
assert (V/'ruff-check.log').read_text().strip() == 'All checks passed!'
assert '106 files already formatted' in (V/'ruff-format.log').read_text()
assert all(sha(p) == h for p,h in before['protected'].items())
assert hashlib.sha256(Path('research/lifemate/experiments.jsonl').read_bytes()[:before['journal_bytes']]).hexdigest() == before['journal_sha256']
at = now()
head = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
times = [d['elapsed_seconds'] for d in metrics['details']]
timing = {'timeouts':metrics['timeouts'],'execution_errors':metrics['execution_errors'],'p50_seconds':percentile(times,.5),'p95_seconds':percentile(times,.95),'wall_seconds':verified['last_job']['elapsed_seconds'],'platform':'Apple M3; cooperative deadline; no CUDA inference'}
path = 'research/lifemate/g1-control-dev-b-gold-summary-01.json'
assert not Path(path).exists()
artifacts = {**verified['artifacts'],'outputs/g1-control-dev-b-gold-01.metrics.json':{'sha256':sha('outputs/g1-control-dev-b-gold-01.metrics.json')}}
report = {'task':'T008','at':at,'run_id':plan['members']['control']['id'],'pair_id':plan['pair_id'],'pair_role':'control','status':'complete-evaluated','decision':'reference-complete-g1-pending','samples':80,'score':metrics['score_with_recorded_timeouts'],'unadjusted_proxy_score':metrics['score'],'state_match_rate':metrics['state_match_rate'],'timing':timing,'config':run['config'],'provenance':{k:run[k] for k in ['commit','working_tree_dirty','source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256','mode','created_at','completed_at']},'plan':'research/lifemate/g1-confirmation-plan-01.json','artifacts':artifacts,'integrity':{'passed':True,'checks':len(verified['checks']),'actual_calls_preserved':True,'executed_calls':verified['executed_calls']},'budget':{'dev_b_uses':2,'validation_uses':0,'additional_charge':0},'g1_passed':False,'candidate_status':'reserved-not-started','tests':{'unittest':225,'skips':0,'ruff':'PASS','format':'PASS'},'evidence':str(V),'limitations':['Gold-transcript train proxy, not official competition score or audio quality.','G1 remains pending until the reserved candidate completes; never rerun this control.','Timing is measured on M3, not CUDA or a hard-watchdog guarantee.']}
atomic_write(path,report)
append_experiment('research/lifemate/experiments.jsonl',{'id':report['run_id'],'pair_id':plan['pair_id'],'pair_role':'control','at':at,'partition':'dev-B','commit':head,'inference_commit':run['commit'],'decision':report['decision'],'reason':'The reserved baseline completed80/80 predictions and traces, exit0;28 integrity checks passed. Existing artifacts scored once; candidate and G1 decision pending. No new held-out charge or inference.','samples':80,'score':report['score'],'unadjusted_proxy_score':report['unadjusted_proxy_score'],'timing':timing,'config':run['config'],'provenance':report['provenance'],'artifacts':artifacts,'summary':path,'dev_b_uses':2,'validation_uses':0,'new_heldout_uses':0})
def patch(s):
    assert not s['running_jobs'] and s['dev_b_uses'] == 2
    s['g1_confirmation'].update(status='control-complete-candidate-reserved',recheck_after_s=1200)
    s['g1_confirmation']['members']['control'].update(status='complete-evaluated',summary=path,score=report['score'],timing=timing,completed_at=verified['last_job']['ended'],scored_at=at)
    s['g1_pair_reservation']['status']='control-complete-candidate-reserved'
    for q in s['queue']:
        if q['id'] == report['run_id']:
            q.update(status='complete-evaluated',completed_at=verified['last_job']['ended'],summary=path)
    s['next_step']='T008 control verified and evaluated80/80; launch already-reserved C1 candidate with exact pinned source/command, --resume, no additional dev-B charge. Both-run decision and default switch remain pending; source still frozen.'
    s['completed_steps'].append('T008-G1-control-complete-evaluated')
    s['t008_verification'].update(at=at,status='CONTROL_COMPLETE_CANDIDATE_PENDING',evidence=str(V),control_integrity=str(V/'control-integrity.json'),control_summary=path,tests=225,ruff='PASS')
    return s
update_state('outputs/autopilot-state.json',patch)
p=Path('research/lifemate/HANDOFF.md')
text=p.read_text()
lines=text.splitlines();lines[0]=f'# HANDOFF — cập nhật {at}, RUNNING'
text='\n'.join(lines)+'\n'
text=text.replace('Output outputs/g1-control-dev-b-gold-01.jsonl/.traces.jsonl/.run.json;80/80 rows,chưa chấm;T008 sở hữu evaluate+candidate,queue status chờ T008 reconcile.',f'Control80/80 verified+evaluated:score{report["score"]:.6f},timeout2,P95{timing["p95_seconds"]:.4f}s;28 integrity checks PASS;actual190 calls preserved.')
text=text.replace('Reservation+2 member events và control launch journaled;completed-run aggregate từng member còn pending;không rerun completed config.','Control completed-run aggregate journaled once;summary g1-control-dev-b-gold-summary-01.json;candidate aggregate pending;không rerun control.')
text=text.replace('P2 freeze sớm;T008 control process complete,candidate queued,reserved2/6;T008 chấm+launch candidate khi slot trống,không charge thêm.','P2 freeze sớm;T008 control complete+scored,candidate queued,reserved2/6;launch candidate on pinned source,không charge thêm.')
text=text.replace('225 unittest/no skips,Ruff106 files PASS;evidence .codex-orchestrator/verification/T008-launch-01/;recheck1200s.','225 unittest/no skips,Ruff106 files PASS;evidence .codex-orchestrator/verification/T008-candidate-01/;candidate launch pending.')
assert len(text.splitlines()) <=150
tmp=p.with_name('.HANDOFF.T008.tmp');tmp.write_text(text);os.replace(tmp,p)
print(json.dumps({'status':'control-complete-evaluated','score':report['score'],'timing':timing,'dev_b_uses':2,'summary':path}))
