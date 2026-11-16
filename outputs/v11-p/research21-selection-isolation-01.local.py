import collections,hashlib,json,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from autopilot_state import atomic_write,now
from build_trajectories import allowed_specs
from lifemate.data import read_jsonl,make_input,select_rows,tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import PolicyBank,PolicyBackend
from render_fewshot_training import CaptureBackend
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
plan_path=Path('research/lifemate/v11-p-research21-plan.json')
plan=json.loads(plan_path.read_text())
out=Path('outputs/v11-p/research21-selection-isolation-01.json');assert not out.exists()
paths=[Path(plan['control']),Path(plan['candidate'])]
runs=[json.loads(p.with_suffix('.run.json').read_text()) for p in paths]
assert all(r['status']=='complete' and r['samples']==152 for r in runs)
for key in ['source_sha256','models','dataset_sha256','selection_sha256','manifest_sha256']:
 assert runs[0][key]==runs[1][key],key
for name,expected in runs[0]['source_sha256'].items():assert sha(Path('src/lifemate')/name)==expected
root=Path('../../../Downloads/train+public_test')
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A');catalog=tools_from_catalog(root,'train')
preds=[{r['id']:r for r in read_jsonl(p)} for p in paths]
traces=[{r['id']:r for r in read_jsonl(p.with_suffix('.traces.jsonl'))} for p in paths]
score_paths=[p.with_suffix('.score-details.json') if p.with_suffix('.score-details.json').exists() else p.with_suffix('.score.details.json') for p in paths]
scores=[json.loads(p.read_text())['candidate'] for p in score_paths]
asr=[json.loads(p.with_suffix('.asr.json').read_text()) for p in paths]
assert asr[0]==asr[1], 'Recorded ASR differs; cannot attribute only to demonstrations'
assert all(r['config']['asr_model']=='models/v7-b-asr2-8bit-01' for r in runs)
details=[{r['id']:r for r in s['details']} for s in scores]
assert all(set(m)=={r['id'] for r in rows} for m in [*preds,*traces,*details])
tok=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
banks=[DynamicBank('outputs/e5-fewshot-bank-v4-02'),PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='quota',calibration='outputs/v11-p/quota-calibration-01.policy.json')]
for bank,run in zip(banks,runs,strict=True):assert bank.pin==run['config']['fewshot_provenance']
group_rows=collections.defaultdict(list);cases=[]
for n,row in enumerate(rows):
 sid=row['id'];item=make_input(row,'train',asr[0]);messages=build_messages(item)
 tools=[{'type':'function','function':s} for s in allowed_specs(item,catalog)]
 captured=[]
 for i,(bank,Wrapper) in enumerate(zip(banks,[FewShotBackend,PolicyBackend],strict=True)):
  capture=CaptureBackend(tok);wrapper=Wrapper(capture,bank,item,source_id=sid,token_budget=2048)
  wrapper.complete(messages,256,time.monotonic()+60,tools)
  turn=wrapper.turns[0];recorded=traces[i][sid]['fewshot']['turns'][0]
  assert turn==recorded,(sid,i,turn,recorded)
  text=tok.apply_chat_template(capture.messages,tools=tools,tokenize=False,add_generation_prompt=True,enable_thinking=False)
  ids=tok.apply_chat_template(capture.messages,tools=tools,tokenize=True,return_dict=False,add_generation_prompt=True,enable_thinking=False)
  assert len(ids)==recorded['prompt_tokens']
  captured.append((text,ids,turn))
 same_text=captured[0][0]==captured[1][0];same_ids=captured[0][1]==captured[1][1];assert same_text==same_ids
 same_sources=captured[0][2]['source_ids']==captured[1][2]['source_ids'];assert same_sources==same_text
 a,b=[d[sid] for d in details];delta=b['score_with_recorded_timeouts']-a['score_with_recorded_timeouts']
 pred_equal=preds[0][sid]==preds[1][sid]
 generated=[]
 for ts in traces:
  generated.append([e['model_output'] for e in ts[sid]['trace'] if 'model_output' in e])
 c={'id':sid,'same_prompt_tokens':same_ids,'same_selected_sources':same_sources,'same_prediction':pred_equal,'same_generated_outputs':generated[0]==generated[1],'score_delta':delta,'before_score':a['score_with_recorded_timeouts'],'after_score':b['score_with_recorded_timeouts'],'before_false_empty':a['predicted_calls']==0 and a['gold_calls']>0,'after_false_empty':b['predicted_calls']==0 and b['gold_calls']>0,'first_prompt_sha256':[hashlib.sha256(x[0].encode()).hexdigest() for x in captured],'selected_sources':[x[2]['source_ids'] for x in captured]}
 group_rows['identical_prompt' if same_ids else 'changed_prompt'].append(c);cases.append(c)
 if (n+1)%40==0:print('verified',n+1,flush=True)
summary={}
for name,cs in group_rows.items():
 summary[name]={'samples':len(cs),'predictions_changed':sum(not c['same_prediction'] for c in cs),'generated_outputs_changed':sum(not c['same_generated_outputs'] for c in cs),'score_improved':sum(c['score_delta']>0 for c in cs),'score_regressed':sum(c['score_delta']<0 for c in cs),'total_delta_points_contribution':sum(c['score_delta'] for c in cs)*100/152,'false_empty_before':sum(c['before_false_empty'] for c in cs),'false_empty_after':sum(c['after_false_empty'] for c in cs)}
report={'time':now(),'plan':str(plan_path),'plan_sha256':sha(plan_path),'script_sha256':sha(__file__),'source_sha256':{str(p):sha(p) for p in paths},'run_sha256':{str(p.with_suffix('.run.json')):sha(p.with_suffix('.run.json')) for p in paths},'recorded_asr_identical':True,'recorded_asr_sha256':[sha(p.with_suffix('.asr.json')) for p in paths],'samples':152,'firstturn_selections_reproduced':304,'summary':summary,'cases':cases,'model_loaded':False,'ToolEnv_created':False,'limitations':['Descriptive devA comparison; no policy tuning or new variant.','Same firstprompt does not prove same recurrent numerical state or timing; actualmodel outputs are observed only.','Audio marginal quota-versusBM25 differences do not override failed mainE5 paired qualification or permit Kaggle promotion.']}
assert abs(sum(s['total_delta_points_contribution'] for s in summary.values())-(scores[1]['score_with_recorded_timeouts']-scores[0]['score_with_recorded_timeouts']))<1e-10
atomic_write(out,report);print(json.dumps(summary))
