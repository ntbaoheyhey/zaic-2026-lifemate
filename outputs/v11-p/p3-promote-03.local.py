"""Construct/review exact terminal MMR BEST; --apply is an explicit local P decision."""
import argparse,copy,json,subprocess
from pathlib import Path
from autopilot_state import atomic_write,locked,now,update_state
from cuda_latency import digest
from retrieval_public_gate import load_retrieval_reference,select_retrieval_snapshot

p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');args=p.parse_args()
job=Path('outputs/kaggle/v11-p-retrieval-a152-01');arm='main-mmr-quota'
review_path=job/'terminal-review-01.json';review=json.loads(review_path.read_text())
assert review['decision']=='qualified-for-promotion-review' and review['retention']['passed']
assert digest(job/'score-01.json')==review['score_sha256']
record=json.loads((job/'run.json').read_text());run,report=load_retrieval_reference(job,job/'score-01.json',arm)
assert run['config']['device']['dtype']=='float16' and run['config']['device']['gpu_name']=='Tesla T4'
assert run['config']['device'].get('dtype_policy') in {None,'float16'}, 'Require measured FP16; legacy frozen entrypoint has no policy field'
state_path=Path('outputs/autopilot-state.json');state=json.loads(state_path.read_text());assert not state['user_paused']
assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='codex/lifemate-autopilot'
research=Path('research/lifemate/BEST.json');output=Path('outputs/BEST.json')
old=json.loads(research.read_text());assert old==json.loads(output.read_text())
source_snapshot=copy.deepcopy(old)
llm=source_snapshot['llm']; measured=record['merged_checkpoints']['model']
candidates=json.loads(Path('outputs/handoff/candidates.json').read_text())['candidates']
candidate=next(c for c in candidates if c['id']==llm['handoff_id'])
assert llm['precision']=='4bit-mlx' and llm['model_path']=='models/v10-d-main-4bit'
assert llm['handoff_id']==candidate['id'] and record['best_snapshot']['llm']['handoff_id']==candidate['model_id']
assert llm['kaggle_source']==candidate['kaggle_source']
assert llm['model_sha256']==candidate['files_sha256']['model.safetensors']==measured['files_sha256']['model.safetensors']
assert llm['tensor_elements']==candidate['tensor_elements']==measured['parameters']
assert llm['export_run_sha256']==candidate['hash']==measured['export_run_sha256']
assert candidate['download_manifest_sha256']==measured['download_manifest_sha256']
assert candidate['files_sha256']==measured['files_sha256']
for key in ('model_path','kaggle_source','model_sha256','tensor_elements'):llm.pop(key)
llm.update(precision='float16',handoff_id=candidate['model_id'])
assert llm==measured['best_llm']
assert source_snapshot==record['best_snapshot'],'Only verified model export metadata and backend representation may differ'
best=copy.deepcopy(record['best_snapshot'])
best.update(id='C1+L3+MMR+L5+ASR2+MAIN200',updated=now(),commit=record['source_commit'],final_candidate=False)
best['retrieval']={'arm':arm,'pin':report['retrieval']['pin'],'reference_job':record['id'],'reference_score':str(job/'score-01.json'),'gate_run_fingerprint':report['gate_run_fingerprint']}
best['scores_kaggle']={**review['candidate'],'runtime':'T4x2/FP16/pip verified','summary':str(job/'score-01.json')}
mac_gold=json.loads(Path('outputs/v11-p/v11-p-main-mmrquota-gold152-01.score.json').read_text())
mac_audio=json.loads(Path('outputs/v11-p/v11-p-main-mmrquota-audio152-01.score.json').read_text())
# Preserve complete original screening reports rather than infer undocumented score keys.
best['scores_mac']={'gold_report':'outputs/v11-p/v11-p-main-mmrquota-gold152-01.score.json','audio_report':'outputs/v11-p/v11-p-main-mmrquota-audio152-01.score.json','note':'Existing paired Mac MLX4bit/diagnostic60s screens; not Kaggle/A30 latency.'}
best['evidence']={'kaggle_summary':str(job/'score-01.json'),'terminal_review':str(review_path),'reference_run':str(job/'results/paired-retrieval'/f'audio152-{arm}.run.json'),'public_use':'No new public score or submission exists at promotion.','prior_best_id':old['id']}
best['retention']={**copy.deepcopy(review['retention']),'best_updated':True,'delta_points':review['paired']['delta_points'],'ci95':review['paired']['ci95'],'control_best_id':old['id'],'final_candidate':False,'dev_b_confirmation':'pending-scheduled-P6','caveat':'Kaggle paired retention only. No public/A30 claim.'}
best['training_render_needed']=True
best['prior_training_bundle']=best.pop('training_bundle',None)
select_retrieval_snapshot(record,best,report)
proposal={'id':'v11-p3-mmr-promotion','time':now(),'status':'reviewable-not-applied','old_best':old,'proposed_best':best,'score_sha256':digest(job/'score-01.json'),'review_sha256':digest(review_path),'public_submission_count_today_requires_check':True}
proposal_path=job/'promotion-proposal-01.json'
if proposal_path.exists():
 prior=json.loads(proposal_path.read_text())
 assert prior['old_best']==old and prior['score_sha256']==proposal['score_sha256'] and prior['review_sha256']==proposal['review_sha256']
 best['updated']=prior['proposed_best']['updated']
 assert best==prior['proposed_best'],'Existing proposal must match the exact revalidated candidate'
else:
 atomic_write(proposal_path,proposal)
if args.apply:
 assert not (job/'promotion-applied-01.json').exists()
 with locked(research),locked(output):
  assert json.loads(research.read_text())==old==json.loads(output.read_text())
  assert not json.loads(state_path.read_text())['user_paused']
  atomic_write(research,best);atomic_write(output,best)
 def promote(state):
  state['best']={'id':best['id'],'manifest':str(research),'dev_a_audio_kaggle':best['scores_kaggle']['score']}
  state['next_step']='P5: prepare private634 from exact retained MMR reference; then Docker under disk limits'
  state['p2_v5']['phase']='v11-P5-MMR-promoted'
  state['p2_v5']['mmr_promotion']=str(job/'promotion-applied-01.json')
  return state
 update_state(state_path,promote)
 with locked('outputs/handoff/candidates.json'):
  path=Path('outputs/handoff/candidates.json');handoff=json.loads(path.read_text())
  handoff['P_v11'].update(updated_at=now(),status='mmr-promoted-kaggle',best_id=best['id'],mmr_promotion=str(proposal_path),note='MMR retained on Kaggle. Finish already frozen E5 paired R5 pilot consistently; next recipe must explicitly render retained retrieval and own matched control. No fulltrain/publicclaim.')
  handoff['last_update']=now();atomic_write(path,handoff)
 atomic_write(job/'promotion-applied-01.json',{'time':now(),'best_id':best['id'],'proposal_sha256':digest(proposal_path),'best_sha256':digest(research),'output_best_sha256':digest(output),'decision':'promote-exact-retained-MMR'})
print(json.dumps({'proposal':str(proposal_path),'applied':args.apply,'best_id':best['id'],'candidate_score':best['scores_kaggle']['score'],'paired':review['paired']}))
