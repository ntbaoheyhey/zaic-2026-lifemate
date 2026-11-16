import json,subprocess,sys,shutil
from pathlib import Path
sys.path[:0]=['scripts','src']
from autopilot_state import append_experiment,atomic_write,locked,now,update_state
base=Path('outputs/v11-p/v11-p-main-quota-audio152-01')
report=json.loads(base.with_suffix('.score.json').read_text());assert report['mode']=='audio' and report['source_verified'] and report['scores']['candidate']['samples']==152
supervisor=json.loads(Path(str(base)+'-supervisor/run.json').read_text());assert supervisor['status']=='complete' and supervisor['returncode']==0
score=report['scores']['candidate'];control=report['scores']['control'];delta=report['paired']['delta_points'];passed=report['audio_to_kaggle_pass']
assert passed==(delta>0 and report['paired']['ci95'][0]>-0.5 and score['false_empty']<=control['false_empty']+2)
stamp=now();event={'id':base.name,'session':'P','at':stamp,'partition':'dev-A','platform':'mac-mlx','input_mode':'audio','commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'decision':report['decision'],'reason':'Full152 same-day mainE5 audio: delta>0,CIlo>-.5,falseempty increase<=2','samples':152,'score':score['score'],'control_score':control['score'],'paired':report['paired'],'false_empty':score['false_empty'],'control_false_empty':control['false_empty'],'timeouts':score['timeouts'],'execution_errors':score['execution_errors'],'report':str(base.with_suffix('.score.json')),'run_sha256':report['run_sha256'],'best_updated':False}
append_experiment('research/lifemate/experiments.jsonl',event)
with locked('research/lifemate/P-FINDINGS.jsonl'):
 p=Path('research/lifemate/P-FINDINGS.jsonl');rows=[json.loads(x) for x in p.read_text().splitlines()];ident='P11-'+str(max(int(x['id'].split('-')[1]) for x in rows)+1).zfill(3)
 entry={'id':ident,'time':stamp,'claim':f"Full152 quota audio same-day/source/model verified: {score['score']:.6f} vs {control['score']:.6f}, delta {delta:.6f}, CI95 {report['paired']['ci95']}, falseempty {score['false_empty']} vs {control['false_empty']}, timeouts {score['timeouts']}, executionerrors {score['execution_errors']}. Decision {report['decision']}; next Rpart3 then frozen anchor gold. No BEST change.",'evidence':[str(base.with_suffix('.score.json')),'outputs/v11-p/quota-main-audio-diagnosis-01.json'],'status':'confirmed'}
 with p.open('a') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
with locked('outputs/handoff/candidates.json'):
 p=Path('outputs/handoff/candidates.json');h=json.loads(p.read_text());v=h['P_v11']
 v.update(updated_at=stamp,status='quota-audio-complete-waiting-Rpart3',mac_job=None,next_mac_owner='R',note=f"Quota audio complete: {report['decision']}; delta{delta:+.6f},falseempty{score['false_empty']}vs{control['false_empty']}. Rpart3 owns next Mac slot; P requests frozen anchor gold immediately after part3. P2 prompt not final; keep E5 for R5 until Kaggle retention.")
 v['quota_main_audio']={k:event[k] for k in ['score','control_score','paired','false_empty','control_false_empty','decision','report']}
 v['next_P_mac_request']={'job':'v11-p-main-anchor-gold152-01','after_R_job':'v11-r3-pilot64-part3-01','plan':'outputs/v11-p/anchor-gold-supervised-plan-01.json','status':'ready-after-Rpart3','queue_script':'outputs/v11-p/anchor-gold-queue-01.local.py'}
 h['last_update']=stamp;atomic_write(p,h)
def update(s):
 step='After successful Rpart3 terminal and shared lock release, launch frozen anchor gold152 with verified same-day control and supervisor6900s; then score once complete.'
 s['next_step']=step;s['v11'].update(current_step='P2 quota audio complete; waiting Rpart3',mac_job=None,next_mac_owner='R',next_step=step,quota_main_audio_report=str(base.with_suffix('.score.json')))
 return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');s=p.read_text().splitlines()
s[2]='user_paused=false; repo zaic, nhánh codex/lifemate-autopilot; đĩa'+str(round(shutil.disk_usage('.').free/2**30))+'GiB NORMAL.'
s[3]=f'Quota audio152 COMPLETE {stamp[11:19]}; {report["decision"]}; Rpart3 nhận lượt Mac.'
s[4]='Không claim Kaggle mở; anchor gold sau Rpart3, chờ waiter được launch.'
s=[x.replace('Đợi audio supervisor COMPLETE→scripts/score_mac_retrieval.py (CLI cần supervisor)→1journal→Rpart3.','Sau Rpart3 COMPLETE và nhả khóa: launch anchor gold152 theo queue đã preflight.') for x in s]
s=[('Quota audio '+f"{score['score']:.3f}vs{control['score']:.3f}, Δ{delta:+.3f}, falseempty{score['false_empty']}vs{control['false_empty']}; {report['decision']}; {ident}.") if x.startswith('Plan: outputs/v11-p/quota-audio') else x for x in s]
assert len(s)<=30;t=p.with_suffix('.tmp');t.write_text('\n'.join(s)+'\n');t.replace(p)
print(json.dumps(event,ensure_ascii=False));print(entry['claim'])
