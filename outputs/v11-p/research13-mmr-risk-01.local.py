import collections, hashlib, json, random, sys, time
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from diagnose_v10 import selected
from lifemate.data import make_input, tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json
from p11_fewshot_policy import PolicyBank
plan_path=Path('research/lifemate/v11-p-research13-plan.json')
plan=json.loads(plan_path.read_text());out=Path('outputs/v11-p/research13-mmr-risk-01.json');assert not out.exists()
prior=json.loads(Path('outputs/v11-p/research12-mmr-quota-heldout-01.json').read_text())
frozen={(r['id'],r['arm']):r for r in prior['details']}
recorded={r['id']:r for r in json.loads(Path('outputs/v11-p/heldout-demo-audit-01.json').read_text())['details'] if r['arm']=='quota'}
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train')
transcripts=json.loads(Path('outputs/p4-train-asr-01/transcripts.json').read_text())
bank=PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='quota',calibration='outputs/v11-p/quota-calibration-01.policy.json')
assert bank.empty_threshold is None
examples={r['id']:r for r in bank.examples};assert not set(examples)&{r['id'] for r in rows}
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stub=SimpleNamespace(tokenizer=tokenizer,context_limit=16384,complete=lambda *a,**k:None)
stats={arm:{mode:collections.Counter() for mode in ['gold','audio']} for arm in ['BM25','quota','mmr_quota']}
details=[];verified=0
for index,row in enumerate(rows,1):
 wanted={c['name'] for c in row['label']['tool_calls']}
 available=['gold']+(['audio'] if 'audio' in frozen[row['id'],'BM25'] else [])
 for mode in available:
  item=make_input(row,'train',transcripts if mode=='audio' else None)
  allowed={n for app in item['context']['installed_apps'].values() for n in app['tools']}|{'sys.ask_missing_info'}
  tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
  backend=FewShotBackend(stub,bank,item,source_id=row['id'],token_budget=2048)
  backend.complete(build_messages(item),256,time.monotonic()+60,tools)
  quota_ids=backend.turns[0]['source_ids']
  if mode=='gold':
   assert quota_ids==recorded[row['id']]['selected_ids']
   assert backend.turns[0]['additional_tokens']==recorded[row['id']]['additional_tokens'];verified+=1
  choices={'quota':quota_ids,**{arm:frozen[row['id'],arm][mode]['ids'] for arm in ['BM25','mmr_quota']}}
  sample={'id':row['id'],'mode':mode,'wanted_count':len(wanted),'arms':{}}
  for arm,ids in choices.items():
   names={n for rid in ids for n in examples[rid]['tool_names']}
   values={'covered_names':len(names&wanted),'extra_names':len(names-wanted),'missing_names':len(wanted-names),'demo_names':len(names),'empty_demos':sum(not examples[rid]['actual_calls'] for rid in ids),'zero_coverage_nonempty_query':int(bool(wanted) and not(names&wanted)),'all_wanted_covered_nonempty_query':int(bool(wanted) and wanted<=names),'no_call_query_exposed_to_call_demos':int(not wanted and any(examples[rid]['actual_calls'] for rid in ids))}
   if arm in ['BM25','mmr_quota']:assert values['covered_names']==frozen[row['id'],arm][mode]['covered']
   st=stats[arm][mode];st.update(values);st['samples']+=1;st['wanted_names']+=len(wanted);st['no_call_queries']+=not wanted
   sample['arms'][arm]={'ids':ids,**values}
  details.append(sample)
 if index%25==0:print(index,flush=True)
assert verified==150 and len(details)==299
pairs={}
for control in ['BM25','quota']:
 pairs[control]={}
 for mode in ['gold','audio']:
  data=[x for x in details if x['mode']==mode]
  delta=[x['arms']['mmr_quota']['covered_names']-x['arms'][control]['covered_names'] for x in data]
  extra=[x['arms']['mmr_quota']['extra_names']-x['arms'][control]['extra_names'] for x in data]
  rng=random.Random(2026);boot=sorted(sum(delta[rng.randrange(len(delta))] for _ in delta)/len(delta) for _ in range(10000))
  pairs[control][mode]={'samples':len(delta),'coverage_gain_samples':sum(x>0 for x in delta),'coverage_loss_samples':sum(x<0 for x in delta),'coverage_equal_samples':sum(x==0 for x in delta),'covered_name_total_delta':sum(delta),'extra_name_total_delta':sum(extra),'mean_covered_name_delta':sum(delta)/len(delta),'bootstrap_mean_ci95':[boot[250],boot[9749]],'bootstrap_seed':2026,'bootstrap_repeats':10000}
report={'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'source_report_sha256':hashlib.sha256(Path('outputs/v11-p/research12-mmr-quota-heldout-01.json').read_bytes()).hexdigest(),'partition':'train-heldout','model_loaded':False,'ToolEnv_created':False,'quota_gold_choices_tokens_verified':verified,'stats':stats,'paired_mmr_quota_vs':pairs,'details':details,'decision':'descriptive-only-existing-queue-unchanged','limitation':'Extra demo tool names are exposure, not incorrect agent actions. Labels are used for analysis only. Coverage CI is on tool-name counts per query, not agent score. Cached ASR is an older platform. No causal inference or new selection gate.'}
atomic_json(out,report);print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=False))
