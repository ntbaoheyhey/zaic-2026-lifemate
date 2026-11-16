import fcntl,hashlib,json,os,shutil,subprocess,tempfile,tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
M=Path('/Users/bao/Documents/ChatGPT/zaic');H=M/'outputs/handoff/v22';C=H/'C';now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def atomic(p,d):
 with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
 os.replace(tmp,p)
def bus(name,change):
 p=H/(name+'.json')
 with p.with_suffix('.json.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);change(d);d['updated_at']=now;atomic(p,d)
Dhead=subprocess.check_output(['git','rev-parse','HEAD'],cwd='/Users/bao/.codex/worktrees/v26d/zaic',text=True).strip()
def upd_D(d):
 old=d['v261_CN5_proactive_review'];d.setdefault('v261_CN5_proactive_review_history',[]).append(old)
 d['v261_CN5_proactive_review']={**old,'time':now,'D_head':Dhead,'blocker':'Exact CN-5 selected eligible refinement and completed public/traces/matched gates are not yet delivered. Token-all A152 fails without rounding; token-recovery A152 passes but public gate evidence remains pending.','parallel_C_work':{'completed':['ASR mirror operations review','token-all and token-recovery A152 independent reviews','seven version1 T4 attachment reviews','six G1 public launch bindings','B provisional proof transport and synthetic runtime'],'public_files_measured':27},'scope':'Dependency on completed evidence and D selection; prior exact rule GO retained, no candidate or final-flags approval inferred.'}
 d['v261_G1_reference_dependency']={'time':now,'status':'COMPLETED_REFERENCE_PENDING','jobs':['v26d-f4-public-recovery-date-01','v26d-f4-a152-recovery-date-01'],'deadline':'2026-11-15T13:30:00+07:00','scope':'Both jobs have launch evidence; C does not operate them. Need exact completed whole-object reference to compare G1.'}
 entry=d['v261_token_recovery_A152_review'];p=C/'v261D-token-all-A152-independent-review.json';entry['reused_control_review']=str(p.relative_to(M));entry['reused_control_review_sha256']=sha(p)
bus('C2D',upd_D)
def upd_A(d):
 d['v261_G1_result_dependency']={'time':now,'status':'COMPLETED_OUTPUTS_PENDING','jobs_verified':6,'matched_D_public_reference':'v26d-f4-public-recovery-date-01','matched_D_A152_reference':'v26d-f4-a152-recovery-date-01','next':'Send exact collected checkpoint/public pins; C will review immediately within15 minutes. Compare emitted skipped_steps to selected state.skips and append immutable correction receipts where needed.','C_work_advanced':'Verified six launch bindings,2665 input files and seven D T4 attachments; refreshed27 public counter reports.'}
 entry=d['v261_token_recovery_A152_review'];p=C/'v261D-token-all-A152-independent-review.json';entry['reused_control_review']=str(p.relative_to(M));entry['reused_control_review_sha256']=sha(p)
bus('C2A',upd_A)
def upd_B(d):
 d['v261_final_package_dependency']={'time':now,'status':'D_FREEZE_AND_FINAL_RUNTIME_PROOFS_PENDING','completed':'Four notebook payload/guard checks and independent network-none mounted-source synthetic dispatch PASS. C-created probe exited0 and its exact container was removed.','pending':['D final frozen source and final_flags/default_config','regenerated exact proof inputs and complete1262-file dossier attachment','actual offline smoke, GPU parity, final image and tar evidence'],'scope':'All current GO entries are provisional preparation only. S1 exact tar GO is unchanged; C4 remains open.'}
bus('C2B',upd_B)
launch=load(C/'v261B-runtime-probe/launch.json')
cleanup={'time':now,'container_id':launch['container_id'],'status':'REMOVED','observed_evidence':'docker inspect returned exit1 and error: no such object for this exact C-created container; independent probe had exited0.','only_C_container_affected':True}
cp=C/'v261B-runtime-probe/cleanup.json'
if not cp.exists():atomic(cp,cleanup)
reports=['v261A-skipped-steps-fix-review.json','v261D-F5-hardware-addendum.json','v261B-proof-transport-independent.json','v261B-runtime-probe/result.json','v261D-asr-mirror-operations-review.json','v261D-token-all-A152-independent-review.json','v261D-token-recovery-A152-independent-review.json','v261A-public-input-and-launch-review.json','v261D-round2-hardware-review.json']
review_rows=[]
for rel in reports:
 p=C/rel;d=load(p);review_rows.append({'report':str(p.relative_to(M)),'report_sha256':sha(p),'status':d['status'],'review_time':d.get('time')})
active=[]
for p in Path('/Users/bao/.codex/automations').glob('*/automation.toml'):
 d=tomllib.loads(p.read_text())
 if d.get('target_thread_id')=='01a1dd3a-25cb-77d2-9eae-26eee30ed8a9' and d.get('status')=='ACTIVE':active.append(d)
assert len(active)==1 and active[0]['id']=='lifemate-v26-1-c-m-i-15-ph-t' and active[0]['rrule']=='FREQ=MINUTELY;INTERVAL=15'
free=shutil.disk_usage(M).free/1024**3;assert free>=60
previous_now=(H/'C-NOW.md').read_text().splitlines()[0].split(' | ')[0]
heartbeat=C/'v26-heartbeat-latest.json';old=load(heartbeat);archive=C/'v26-heartbeat-before-20261115T1112.json'
if not archive.exists():archive.write_bytes(heartbeat.read_bytes())
record={'time':now,'status':'ADVANCED_B_RUNTIME_A_LAUNCHES_D_OPERATIONS_AND_A152_REVIEWS','policy':'v26.1 R5-9','previous_NOW':previous_now,'heartbeat_gap':None,'owned_GPU_accounts':[],'idle_owned_accounts':[],'C_operational_pause':None,'current_user_action_required':False,'inputs_sha256':{n:sha(H/n) for n in ('A2C.json','D2C.json','B2C.json','PUBLIC.md')},'prior_heartbeat_archive':str(archive.relative_to(M)),'prior_heartbeat_sha256':sha(archive),'reviews_closed_or_recorded':review_rows,'C_commit':'e4c4caef','D_head':Dhead,'counter_refresh':load(C/'v26-counter-refresh.json'),'F5_public':{'delivery':'NO-GO','hardware':'T4 independently bound','timeouts_at_50':1,'T4_over27_5':50,'baseline_T4_over27_5':38},'G1_skip_metadata':'RESOLVED_SOURCE_AND_HISTORICAL_ANNOTATIONS; append correction on later collection if needed','B_runtime_probe':{'status':'PASS_PROVISIONAL_ONLY','container_removed':True,'model_inference':False,'GPU_parity':False,'final_tar_GO':False},'pending_requests':[],'dependencies':{'CN5':'D exact eligible selected public/traces/matched gates; C verdict due2026-11-15T14:00+07:00','G1':'six completed public outputs plus matched D recovery-date reference; both D reference jobs launched','B':'D freeze, regenerated proof source/config,1262-file dossier,actual smoke/parity/final tar'},'done':['C0','C1'],'open':['C2','C3','C4'],'calendar':{'C2_frozen_controller':'2026-11-15T21:30:00+07:00','S2_pre':'2026-11-16T07:00:00+07:00','C3_counters_through':'2026-11-16T14:00:00+07:00','final_image_verdict':'2026-11-16T20:45:00+07:00'},'current_C_calendar_misses':[],'active_current_chat_schedules':1,'schedule_id':active[0]['id'],'schedule_verified_at':now,'free_gib':free,'no_training_model_load_GPU_network_or_remote_mutation':True,'next':'Review new A/D/B request immediately; inspect D commits and A checkpoints/public outputs at the next15-minute heartbeat.'}
atomic(heartbeat,record)
lines=[f'{now} | v26.1 active; previous NOW {previous_now}; heartbeat_gap none.','v26-C active, replaces v24-C','Owned GPU accounts: none; idle owned accounts: none; no C operational pause.','D ASR transport GO; token-all A152 FAIL -1.0034556087; token-recovery PASS +0.2392344498.',f'CN5 exact selected public/traces/matched gates pending D; C verdict Sun14:00; D HEAD {Dhead[:8]}.','A six launch/source/checkpoint bindings and2665 input files PASS; completed public/reference pending.','A skipped_steps fix and six historical annotations resolved; audit/append on each later collection.','F5 recovery cap3 exact T4 binding PASS; delivery NO-GO: timeout1,slow50 vs38.','C3 refreshed27 public files; three historical paths missing; new D seven T4 attachments PASS.','B four proof transports and independent synthetic Docker runtime PASS only; final freeze/parity/tar pending.',f'Exactly one current-chat15-minute schedule active; {free:.1f}GiB free; no user action required.','Open C2 Sun21:30, S2-pre Mon07:00, C3 Mon14:00, final image Mon20:45.']
p=H/'C-NOW.md'
with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:f.write('\n'.join(lines)+'\n');tmp=f.name
os.replace(tmp,p)
print(json.dumps({'time':now,'status':record['status'],'reviews':len(review_rows),'active_schedules':1,'free_gib':round(free,2),'open':record['open'],'NOW_lines':len(lines),'pending_requests':0}))
