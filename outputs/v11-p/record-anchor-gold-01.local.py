import json,subprocess,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from autopilot_state import append_experiment,atomic_write,locked,now,update_state
base=Path('outputs/v11-p/v11-p-main-anchor-gold152-01')
report=json.loads(base.with_suffix('.score.json').read_text())
assert report['arm']=='main-anchor' and report['mode']=='gold' and report['source_verified'] and report['scores']['candidate']['samples']==152
supervisor=json.loads(Path(str(base)+'-supervisor/run.json').read_text());assert supervisor['status']=='complete' and supervisor['returncode']==0
score=report['scores']['candidate'];control=report['scores']['control'];delta=report['paired']['delta_points'];passed=report['gold_to_audio_pass'];assert passed==(delta>=1)
job='v11-p-main-anchor-audio152-01' if passed else 'v11-p-main-repair-gold152-01'
plan='outputs/v11-p/anchor-audio-supervised-plan-01.json' if passed else 'outputs/v11-p/repair-gold-supervised-plan-01.json'
stamp=now();event={'id':base.name,'session':'P','at':stamp,'partition':'dev-A','platform':'mac-mlx','input_mode':'gold','commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'decision':report['decision'],'reason':'Full152 same-day mainE5 paired gold gate requires delta>=1','samples':152,'score':score['score'],'control_score':control['score'],'paired':report['paired'],'false_empty':score['false_empty'],'control_false_empty':control['false_empty'],'timeouts':score['timeouts'],'execution_errors':score['execution_errors'],'report':str(base.with_suffix('.score.json')),'run_sha256':report['run_sha256'],'best_updated':False}
append_experiment('research/lifemate/experiments.jsonl',event)
with locked('research/lifemate/P-FINDINGS.jsonl'):
    p=Path('research/lifemate/P-FINDINGS.jsonl');rows=[json.loads(x) for x in p.read_text().splitlines()];ident='P11-'+str(max(int(x['id'].split('-')[1]) for x in rows)+1).zfill(3)
    entry={'id':ident,'time':stamp,'claim':f"Full152 anchor gold same-day/source/model verified: {score['score']:.6f} vs {control['score']:.6f}, delta {delta:.6f}, CI95 {report['paired']['ci95']}, falseempty {score['false_empty']} vs {control['false_empty']}, timeouts {score['timeouts']}, executionerrors {score['execution_errors']}. Decision {report['decision']}; next {job} after R7 first-arm slot. No BEST or Kaggle change.",'evidence':str(base.with_suffix('.score.json')),'status':'confirmed'}
    with p.open('a') as f:f.write(json.dumps(entry,ensure_ascii=False)+'\n')
with locked('outputs/handoff/candidates.json'):
    p=Path('outputs/handoff/candidates.json');h=json.loads(p.read_text());v=h['P_v11']
    v.update(updated_at=stamp,status='anchor-gold-complete-waiting-R7',mac_job=None,next_mac_owner='R',note=f"Anchor gold complete: {report['decision']}, delta{delta:+.6f}. R7 first arm owns next Mac slot. P requests {job} after v11-r7-l16-t32-blanket-01 releases, before further R7 arms. E5 remains frozen for R5 until Kaggle retention; no new prompt retained.")
    v['anchor_main_gold']={k:event[k] for k in ['score','control_score','paired','false_empty','control_false_empty','decision','report']}
    v['next_P_mac_request']={'job':job,'after_R_job':'v11-r7-l16-t32-blanket-01','plan':plan,'status':'ready-after-R7-first-arm'}
    h['last_update']=stamp;atomic_write(p,h)
def update(s):
    step=f'After R7 first arm terminal and shared lock release, launch {job} with same-day/source/model checks and supervisor6900s.'
    s['next_step']=step;s['v11'].update(current_step='P2 anchor gold complete; waiting R7 first arm',mac_job=None,next_mac_owner='R',next_step=step,anchor_main_gold_report=str(base.with_suffix('.score.json')))
    return s
update_state('outputs/autopilot-state.json',update)
p=Path('research/lifemate/P-NOW.md');s=p.read_text().splitlines()
s[3]=f"Anchor gold152 COMPLETE {stamp[11:19]}; Δ{delta:+.3f}; {report['decision']}; R7 nhận lượt."
s[4]='R3smoke acc8 đang chạy; P khôngclaimKaggle; R7first-arm rồi tới P.'
s[7]=f'Đợi R7first-arm terminal/nhảkhóa; guard rồi launch {job}.'
s[13]=f'Anchor gold {score["score"]:.3f}vs{control["score"]:.3f}; falseempty{score["false_empty"]}vs{control["false_empty"]}; {ident}.'
assert len(s)<=30;t=p.with_suffix('.tmp');t.write_text('\n'.join(s)+'\n');t.replace(p)
print(json.dumps(event,ensure_ascii=False));print(entry['claim'])
