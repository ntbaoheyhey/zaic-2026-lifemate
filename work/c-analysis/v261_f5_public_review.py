from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import base64, hashlib, json, subprocess, sys, fcntl, os
R=Path('/Users/bao/Documents/ChatGPT/zaic'); B=R/'outputs/handoff/v22'; C=Path.cwd(); D=Path('/Users/bao/.codex/worktrees/v26d/zaic'); KIT=Path.home()/'Downloads/train+public_test'
sys.path[:0]=[str(D/'scripts'),str(D/'src'),str(C/'scripts')]
from v22_assets import expand_assets
from v26_results import checked_collection, bind_public_measurement, delivery_gates
from v26_counters import read_rows, markdown_row
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
req=load(B/'D2C.json')['v26_F5_recovery_public_result'];job=req['job'];commit=req['controller_commit'];stage=R/'work/v26d/public'/job
assert sha(R/req['public_file'])==req['public_sha256'];assert sha(R/req['counter_report'])==req['counter_report_sha256'];assert sha(R/req['gate_receipt'])==req['gate_receipt_sha256']
counter_path=B/f'C/analysis-public/{job}-counters.json';own=load(counter_path);assert own['counters']==req['counters'];assert own['sha256']==req['public_sha256']
prior_path=B/'C/v26D-F5-candidate-A152-independent-review.json';prior=load(prior_path);jobs=[job,req['candidate_A152_job'],req['control_A152_job']];checks={};specs={};pres={}
for current in jobs:
    directory,pre,receipt=checked_collection(R,current);plan=load(directory/'launch/plan.local.json');expanded=expand_assets(plan,directory/'shared-assets')
    for name,pin in pre['source_overlay_sha256'].items():
        raw=subprocess.check_output(['git','show',commit+':'+name],cwd=R);assert hashlib.sha256(raw).hexdigest()==pin;assert base64.b64decode(expanded['files'][name])==raw
    checks[current]={'plan_sha256':sha(directory/'launch/plan.local.json'),'collection_sha256':sha(directory/'collected/collection.json'),'preflight_sha256':sha(directory/'launch/cpu-preflight.json'),'collected_files_rehashed':len(receipt['files_sha256']),'source_overlay_sha256':pre['source_overlay_sha256'],'reviewed_source_matches':True}
    pres[current]=pre;specs[current]=pre['checkpoint_spec']
    if current==job:
        for i,part in enumerate([plan,plan['paired_shard']]):
            expanded_part=expand_assets(part,directory/'shared-assets');assert json.loads(base64.b64decode(expanded_part['files']['spec.json']))==specs[current]
            run=load(directory/f'collected/p{i}/public.run.json');assert run['status']=='complete' and run['samples']==317 and run['index']==i and run['watchdog_seconds']==run['controller_seconds']==50
    else:
        old=prior['measurement_checks'][current];score_path=directory/'A152.score.json';score=load(score_path);assert sha(score_path)==old['score_sha256'];assert checks[current]['plan_sha256']==old['plan_sha256'];assert checks[current]['collection_sha256']==old['collection_sha256']==score['collection_sha256'];assert score['spec']==specs[current]
candidate,control=[load(R/'outputs/kaggle'/j/'A152.score.json') for j in jobs[1:]]
bind_public_measurement(pres[job],candidate,control,checks[job]['source_overlay_sha256']);assert checks[job]['plan_sha256']==prior['public_preflight_binding']['plan_sha256']
assert [specs[job]['controller'][k] for k in ['recover_empty_search','date_table','untranslated_fallback']]==[True,False,False];assert specs[job]['controller']['max_recovery_calls']==3
base_report=load(stage/'baseline-counters.json');rule=load(B/'C/v26D-D1-independent-review.json');gates=delivery_gates(own['counters'],base_report['counters'],candidate,control,rule,commit);retained=load(R/req['gate_receipt']);assert all(retained[k]==v for k,v in gates.items());assert not gates['pass'] and own['counters']['timeouts_at_50s']==1
preds=read_rows([R/req['public_file']]);parts=read_rows([R/f'outputs/kaggle/{job}/collected/p{i}/public.jsonl' for i in (0,1)]);assert preds==parts
traces=read_rows([R/f'outputs/kaggle/{job}/collected/p{i}/public.traces.jsonl' for i in (0,1)]);over30=sum(x['elapsed_seconds']>30 for x in traces.values());assert over30==req['T4_over30_samples']==30
validation=subprocess.run([sys.executable,'-m','zaic_tools','--split','public_test','--root',str(KIT),'--validate',str(R/req['public_file'])],cwd=KIT/'public_test',capture_output=True,text=True);assert validation.returncode==0
log=B/f'C/analysis-public/{job}-kit.log';log.write_text(validation.stdout+validation.stderr)
# Preserve the initially caller-declared T4 report; publish a new report with unverified hardware explicit.
own['hardware']='unknown';own['hardware_basis']='No immutable F5 hardware metadata receipt is published to C; enable_gpu alone does not establish T4.';own['counters']['samples_over_27_5s_on_t4']=None
newcounter=B/f'C/analysis-public/{job}-counters-hardware-unverified.json';own['report']=str(newcounter.relative_to(R));newcounter.write_text(json.dumps(own,indent=2,ensure_ascii=False)+'\n')
with (B/'C/v26-counters.md').open('a') as f:
    f.write('\nF5 recovery cap3 hardware attribution correction: the earlier caller-declared T4 row is preliminary; the following row retains measured timings and leaves T4 unverified until exact hardware evidence is supplied.\n\n'+markdown_row(own)+'\n')
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));due=datetime.fromisoformat(req['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'request_time':req['time'],'deadline':due.isoformat(),'within_15_minutes':now<=due,'status':'GO_MEASUREMENT_BINDING_DELIVERY_NO_GO','binding_status':'GO','delivery_status':'NO-GO','job':job,'controller_commit':commit,'public_file':req['public_file'],'public_sha256':req['public_sha256'],'counter_report':str(newcounter.relative_to(R)),'counter_report_sha256':sha(newcounter),'counters':own['counters'],'all_hardware_neutral_counter_fields_match_D':True,'measurement_checks':checks,'prior_A152_review':{'path':str(prior_path.relative_to(R)),'sha256':sha(prior_path),'fresh_score_reexecution':False,'previous_actual_call_sample_count':prior['actual_calls_reexecuted_samples']},'declared_T4_delivery_gates_reproduced':gates,'hardware':'UNVERIFIED_T4_ATTRIBUTION','T4_evidence_request':'D: publish immutable hardware metadata bound to the completed F5 public job version and launch attachments. No new inference requested.','decisive_NO_GO':'One observed timeout at the recorded 50-second watchdog; delivery NO-GO holds independently of GPU attribution.','elapsed_over27_5_count':50,'elapsed_over30_count':30,'lexical_proxy_delta_vs_F4':36,'proxy_is_not_correctness_or_delivery_gate':True,'kit_validator':{'exit_code':0,'samples':634,'log':str(log.relative_to(R)),'sha256':sha(log)},'scope':'Completed exact original-source F5 recovery cap3 measurement only. No slot, public score, final flags, GPU launch or Docker approval. Preserve prior scored F4 recovery-only CN4 and all retained bytes.','auditor_sha256':sha(Path(__file__))}
p=B/f'C/{job}-independent-review.json';p.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');entry={k:report[k] for k in ['time','request_time','deadline','within_15_minutes','status','delivery_status','job','public_file','public_sha256','hardware','T4_evidence_request','scope']};entry.update(report=str(p.relative_to(R)),report_sha256=sha(p))
for filename in ['C2D.json','C2A.json']:
    p=B/filename;lock=p.with_suffix('.json.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX);bus=load(p);bus['v261_F5_recovery_public_review']=entry;bus['updated_at']=now.isoformat()
    if filename=='C2A.json':
        entries=bus.setdefault('public_diffs',[]);row=next((x for x in entries if x.get('sha256')==req['public_sha256']),None)
        if row is None:
            row={'file':req['public_file'],'sha256':req['public_sha256']};entries.append(row)
        row['v26_counters']={'report':str(newcounter.relative_to(R)),'report_sha256':sha(newcounter),'counters':own['counters'],'delta_spurious':36,'flags':['spurious_write_proxy increased by more than 10 calls versus F4-final','timeouts@50 is nonzero'],'scope':'Label-free diagnostics; T4 hardware attribution pending.'}
    tmp=p.with_name(p.name+'.tmp');tmp.write_text(json.dumps(bus,indent=2,ensure_ascii=False)+'\n');os.replace(tmp,p);lock.close()
print(json.dumps(entry))
