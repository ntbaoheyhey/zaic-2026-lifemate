import json,subprocess,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from autopilot_state import append_experiment,atomic_write,locked,now,update_state
base=Path('outputs/v11-p/v11-p-main-quota-gold152-01')
report=json.loads(base.with_suffix('.score.json').read_text());assert report['mode']=='gold' and report['source_verified'] and report['scores']['candidate']['samples']==152
supervisor=json.loads(Path(str(base)+'-supervisor/run.json').read_text());assert supervisor['status']=='complete'
score=report['scores']['candidate'];control=report['scores']['control'];delta=report['paired']['delta_points'];passed=report['gold_to_audio_pass'];assert passed==(delta>=1)
job='v11-p-main-quota-audio152-01' if passed else 'v11-p-main-anchor-gold152-01'
plan='outputs/v11-p/quota-audio-supervised-plan-01.json' if passed else 'outputs/v11-p/anchor-gold-supervised-plan-01.json'
stamp=now();event={'id':base.name,'session':'P','at':stamp,'partition':'dev-A','platform':'mac-mlx','input_mode':'gold','commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'decision':report['decision'],'reason':'Full152 same-day mainE5 paired gold gate requires delta>=1','samples':152,'score':score['score'],'control_score':control['score'],'paired':report['paired'],'false_empty':score['false_empty'],'control_false_empty':control['false_empty'],'timeouts':score['timeouts'],'execution_errors':score['execution_errors'],'report':str(base.with_suffix('.score.json')),'run_sha256':report['run_sha256'],'best_updated':False}
append_experiment('research/lifemate/experiments.jsonl',event)
entry={'id':'P11-065','time':stamp,'claim':f"Full152 quota gold same-day/source/model verified: {score['score']:.6f} vs {control['score']:.6f}, delta {delta:.6f}, CI95 {report['paired']['ci95']}, falseempty {score['false_empty']} vs {control['false_empty']}, timeouts {score['timeouts']}, executionerrors {score['execution_errors']}. Decision {report['decision']}; next {job} after Rpart2. No BEST or Kaggle change.",'evidence':[str(base.with_suffix('.score.json')),'outputs/v11-p/quota-main-gold-diagnosis-01.json'],'status':'confirmed'}
p=Path('research/lifemate/P-FINDINGS.jsonl');assert entry['id'] not in p.read_text()
with p.open('a') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
with locked('outputs/handoff/candidates.json'):
 p=Path('outputs/handoff/candidates.json');h=json.loads(p.read_text());v=h['P_v11']
 v.update(updated_at=stamp,status='quota-gold-complete-waiting-Rpart2',mac_job=None,next_mac_owner='R',note=f"Quota gold complete; {report['decision']}. R part2 owns next Mac slot. P requests {job} immediately after part2, before Rpart3; P2 prompt not final, retain E5 for R5.")
 v['quota_main_gold']={k:event[k] for k in ['score','control_score','paired','false_empty','control_false_empty','decision','report']}
 v['next_P_mac_request']={'job':job,'after_R_job':'v11-r3-pilot64-part2-01','plan':plan,'status':'ready-after-Rpart2'}
 h['last_update']=stamp;atomic_write(p,h)
def update(s):
 next_step=f'After Rpart2 terminal and shared lock release, launch {job} with same-day/source/model checks and supervisor6900s.'
 s['next_step']=next_step;s['v11'].update(current_step='P2 quota gold complete; waiting Rpart2',mac_job=None,next_mac_owner='R',next_step=next_step,quota_main_gold_report=str(base.with_suffix('.score.json')))
 return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');s=p.read_text()
s=s.replace('Mac: quota gold152 chạy10:16:34VN, supervisor63330/worker63331; hạn12:11:34; kiểm tiếp10:54VN.',f"Quota gold152 COMPLETE {stamp[11:19]}VN; Δ{delta:+.3f}; {report['decision']}; Rpart2 nhận khóa.")
s=s.replace('Khi quota đủ152 và metadata complete: chạy outputs/v11-p/score-mac-retrieval.local.py với mode gold.',f'Đợi Rpart2 terminal và nhả khóa, kiểm same-day/source/model rồi launch {job}.')
s=s.replace('Ghi journal/FINDINGS; nhường Rpart2. GoldΔ≥1 mới quota audio; nếu không thì anchor gold.',f'Plan: {plan}; max6900s, đĩa≥120GiB, user_paused=false.')
s=s.replace('Quota đang ghi outputs/v11-p/v11-p-main-quota-gold152-01.jsonl; không chấm partial hoặc chạy lại.',f"Quota gold {score['score']:.3f} vs {control['score']:.3f}; false-empty {score['false_empty']}vs{control['false_empty']}; P11-065; .score.json đã có.")
assert len(s.splitlines())<=30;t=p.with_suffix('.tmp');t.write_text(s);t.replace(p)
print(json.dumps(event,ensure_ascii=False));print(entry['claim'])
