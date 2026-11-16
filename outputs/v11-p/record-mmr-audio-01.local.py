import hashlib,json,os,subprocess
from pathlib import Path
from autopilot_state import append_experiment,atomic_write,locked,now,update_state
base=Path('outputs/v11-p/v11-p-main-mmrquota-audio152-01');path=base.with_suffix('.score.json')
report=json.loads(path.read_text());assert report['arm']=='main-mmr-quota' and report['mode']=='audio' and report['source_verified']
supervisor=json.loads(Path(str(base)+'-supervisor/run.json').read_text());assert supervisor['status']=='complete' and supervisor['returncode']==0
score,control=report['scores']['candidate'],report['scores']['control'];assert score['samples']==control['samples']==152
paired=report['paired'];passed=report['audio_to_kaggle_pass'];assert passed==(paired['delta_points']>0 and paired['ci95'][0]>-.5 and score['false_empty']<=control['false_empty']+2)
if passed:
 from prepare_retrieval_audio import qualify
 qualify(['main-mmr-quota'],report['qualification']);q=Path('outputs/v11-p/mmr-qualified-arms-01.json');assert not q.exists();atomic_write(q,report['qualification'])
stamp=now();event={'id':base.name,'session':'P','time':stamp,'partition':'dev-A','platform':'mac-mlx','input_mode':'audio','commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'decision':report['decision'],'reason':'Complete152same-daymainE5;delta>0/CIlo>-.5/falseempty<=+2','scores':report['scores'],'paired':paired,'report':str(path),'best_updated':False}
append_experiment('research/lifemate/experiments.jsonl',event)
p=Path('research/lifemate/P-FINDINGS.jsonl')
with locked(p):
 ids=[int(json.loads(l)['id'].split('-')[1]) for l in p.read_text().splitlines() if json.loads(l)['id'].startswith('P11-')];fid=f'P11-{max(ids)+1:03}'
 finding={'id':fid,'time':stamp,'claim':f"Terminal152MMRaudio {score['score']:.6f} vs{control['score']:.6f}, delta{paired['delta_points']:+.6f}, CI95{paired['ci95']}, falseempty{score['false_empty']}vs{control['false_empty']}, timeouts{score['timeouts']}, errors{score['execution_errors']}. Decision{report['decision']}; sourceverified and fixedgates unchanged. {'P3qualifiedfilecreated; finalCPU2/preflight4/freshclaim required' if passed else 'NoP3push; reverse after actualRslot'}. RnextMac; E5BEST/prompt retained pendingKaggle.",'evidence':str(path),'status':'confirmed'}
 with p.open('a') as f:f.write(json.dumps(finding,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
p=Path('outputs/handoff/candidates.json')
with locked(p):
 h=json.loads(p.read_text());v=h['P_v11'];v.update(updated_at=stamp,status='MMR-audio-qualified-P3pending' if passed else 'MMR-audio-rejected-reverse-after-R',mac_job=None,next_mac_owner='R',note=f"MMR audio {report['decision']};delta{paired['delta_points']:+.6f};falseempty{score['false_empty']}vs{control['false_empty']}. P released Mac; R owns nextslot. Keep E5forR5 untilKaggle confirms anyprompt change.")
 v['mmr_main_audio']={'report':str(path),'decision':report['decision'],'paired':paired,'score':score['score'],'control_score':control['score'],'false_empty':score['false_empty'],'control_false_empty':control['false_empty']}
 v['next_P_mac_request']={'job':None if passed else 'v11-p-main-reverse-gold152-01','status':'P3-first-no-Mac-request' if passed else 'ready-after-R-release','plan':None if passed else 'outputs/v11-p/reverse-gold-supervised-plan-01.json'};h['last_update']=stamp;atomic_write(p,h)
step='Stage qualified MMR+E5 P3, finalCPU2/preflight4 then freshaccount/source/claim/privatepush' if passed else 'After actualRrelease, launch preregistered reversegold with matchedBM25+E5 controls'
def advance(s):
 s['next_step']=step;s['p2_v5']['phase']='v11-MMR-audio-terminal';s['p2_v5']['mmr_audio_report']=str(path)
 if 'v11' in s:s['v11'].update(current_step=step,mac_job=None,next_mac_owner='R',next_step=step)
 return s
update_state('outputs/autopilot-state.json',advance)
p=Path('research/lifemate/P-NOW.md');lines=p.read_text().splitlines()
for i,line in enumerate(lines):
 if line.startswith('- MMR audio152 RUNNING'):lines[i]=f'- MMR audio152 COMPLETE{stamp[11:16]}:delta{paired["delta_points"]:+.4f},CIlo{paired["ci95"][0]:.4f},falseempty{score["false_empty"]}vs{control["false_empty"]};{report["decision"]}({fid}).'
 elif line.startswith('- Chấm MMR audio terminal152'):lines[i]='- '+step+'; R nhận lượt Mac kế.'
 elif line.startswith('- MMR audio scorer waiter'):lines[i]=f'- MMR audio scorer terminal: {path}; đã ghi1journal, không chạy/chấm lại.'
 elif line.startswith('- Không có retrieval Kaggle'):lines[i]='- MMR đãquaMac,chưaKaggle/submission mới;giữE5choR5.' if passed else '- MMR bịloại;khôngretrievalKaggle/submission mới;giữE5choR5.'
assert len(lines)<=30;p.with_name('.P-NOW.tmp').write_text('\n'.join(lines)+'\n');os.replace(p.with_name('.P-NOW.tmp'),p)
print(json.dumps({'finding':fid,'decision':report['decision'],'paired':paired,'score':score['score'],'control':control['score'],'falseempty':[score['false_empty'],control['false_empty']]}))
