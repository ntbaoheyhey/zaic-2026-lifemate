import collections,hashlib,json,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from autopilot_state import atomic_write,now
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.native_agent import build_messages
from p11_fewshot_policy import PolicyBank,PolicyBackend
from render_fewshot_training import CaptureBackend
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan_path=Path('research/lifemate/v11-p-research19-plan.json')
out=Path('outputs/v11-p/research19-anchor-risk-01.json');assert not out.exists()
old=Path('outputs/v11-p/heldout-demo-audit-01.json')
gold={r['id']:r for r in json.loads(old.read_text())['details'] if r['arm']=='anchor'}
risk=Path('outputs/v11-p/research13-mmr-risk-01.json')
frozen={(r['id'],r['mode']):r for r in json.loads(risk.read_text())['details']}
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train')
cache=Path('outputs/p4-train-asr-01/transcripts.json')
assert sha(cache)=='4d0e3d55c6b7e7d0243f340918a7f453a818e8938074896ffd6268926c90c41e'
transcripts=json.loads(cache.read_text());bank=PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='anchor')
examples={r['id']:r for r in bank.examples};assert not set(examples)&{r['id'] for r in rows}
tok=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stats={arm:{mode:collections.Counter() for mode in ['gold','audio']} for arm in ['BM25','quota','anchor']}
details=[];verified=0;fixed_anchor=0
for n,row in enumerate(rows,1):
 wanted={c['name'] for c in row['label']['tool_calls']}
 for mode in ['gold','audio']:
  if (row['id'],mode) not in frozen:continue
  prior=frozen[row['id'],mode]
  item=make_input(row,'train',transcripts if mode=='audio' else None)
  allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  tools=[{'type':'function','function':{k:catalog[name][k] for k in ('name','description','parameters','returns') if k in catalog[name]}} for name in sorted(allowed) if name in catalog]
  capture=CaptureBackend(tok);backend=PolicyBackend(capture,bank,item,source_id=row['id'],token_budget=2048)
  backend.complete(build_messages(item),256,time.monotonic()+60,tools)
  turn=backend.turns[0];ids=turn['source_ids']
  assert row['id'] not in ids and turn['additional_tokens']<=2048
  e5_candidates=FewShotBank.candidates(bank,item,allowed,row['id'])
  assert ids and ids[0] in {r['id'] for r in e5_candidates}
  fixed_anchor+=1
  if mode=='gold':
   assert ids==gold[row['id']]['selected_ids']
   assert turn['additional_tokens']==gold[row['id']]['additional_tokens'];verified+=1
  names={name for rid in ids for name in examples[rid]['tool_names']}
  values={'covered_names':len(names&wanted),'extra_names':len(names-wanted),'missing_names':len(wanted-names),'demo_names':len(names),'empty_demos':sum(not examples[rid]['actual_calls'] for rid in ids),'zero_coverage_nonempty_query':int(bool(wanted) and not(names&wanted)),'all_wanted_covered_nonempty_query':int(bool(wanted) and wanted<=names),'no_call_query_exposed_to_call_demos':int(not wanted and any(examples[rid]['actual_calls'] for rid in ids))}
  arms={arm:prior['arms'][arm] for arm in ['BM25','quota']};arms['anchor']={'ids':ids,**values}
  for arm,v in arms.items():
   stats[arm][mode].update({k:v[k] for k in values})
   stats[arm][mode]['samples']+=1;stats[arm][mode]['wanted_names']+=len(wanted)
   stats[arm][mode]['more_than_one_empty']+=v['empty_demos']>1
  details.append({'id':row['id'],'mode':mode,'arms':arms,'additional_tokens':turn['additional_tokens']})
 if n%30==0:print(n,flush=True)
assert verified==150 and len(details)==fixed_anchor==299
paired={}
for control in ['BM25','quota']:
 paired[control]={}
 for mode in ['gold','audio']:
  rs=[r for r in details if r['mode']==mode]
  delta=[r['arms']['anchor']['covered_names']-r['arms'][control]['covered_names'] for r in rs]
  paired[control][mode]={'samples':len(rs),'covered_name_delta':sum(delta),'improved_samples':sum(x>0 for x in delta),'regressed_samples':sum(x<0 for x in delta),'changed_selection_samples':sum(r['arms']['anchor']['ids']!=r['arms'][control]['ids'] for r in rs),'empty_demo_delta':sum(r['arms']['anchor']['empty_demos']-r['arms'][control]['empty_demos'] for r in rs),'extra_name_delta':sum(r['arms']['anchor']['extra_names']-r['arms'][control]['extra_names'] for r in rs)}
report={'time':now(),'plan':str(plan_path),'plan_sha256':sha(plan_path),'script_sha256':sha(__file__),'inputs_sha256':{str(p):sha(p) for p in [old,risk,cache]},'policy_pin':bank.pin,'samples':150,'query_modes':299,'gold_selections_and_tokens_reproduced':verified,'fixed_anchor_verified':fixed_anchor,'stats':stats,'paired_anchor_vs':paired,'details':details,'model_loaded':False,'ToolEnv_created':False,'decision':'descriptive-only; mandatory anchor screens unchanged','limitation':'Coverage and empty demos are not agent quality or false-empty predictions. CachedASR is older platform, not current ASR2. No tuning or new gate.'}
atomic_write(out,report);print(json.dumps({k:v for k,v in report.items() if k not in ['details','policy_pin','inputs_sha256']},ensure_ascii=False))
