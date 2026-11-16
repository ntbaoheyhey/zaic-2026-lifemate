"""Audit learner-visited greedy stop prompts against frozen SFT targets; no training."""
import collections,copy,hashlib,json
from pathlib import Path
from transformers import AutoTokenizer
from test_native_agent import NativeBackend
from build_trajectories import render_pair
from lifemate.data import read_jsonl,load_runtime,tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.pipeline import run_sample
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest

def textsha(s):return hashlib.sha256(s.encode()).hexdigest()
root=Path('data');runtime=load_runtime(root,'train');catalog=tools_from_catalog(root,'train');raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')}
tokenizer=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True,trust_remote_code=False)
bank=FewShotBank('outputs/e5-fewshot-bank-v4-02')
mix=Path('outputs/v11-r5-mixed-e5-cpu-01/train-ready.jsonl');mixreport=Path('outputs/v11-r5-mixed-e5-cpu-01/report.json');mr=json.loads(mixreport.read_text());assert mr['files_sha256'][str(mix)]==digest(mix)
index=collections.defaultdict(list)
with mix.open() as f:\n for line in f:\n  r=json.loads(line);index[textsha(r['prompt'])].append({'id':r['id'],'source_id':r['source_id'],'target_sha256':textsha(r['completion']),'terminal':r['terminal']})
hashes={str(p):digest(p) for p in [mix,mixreport,Path(__file__).relative_to(Path.cwd()),Path('src/lifemate/native_agent.py'),Path('src/lifemate/fewshot.py')]}
counts=collections.Counter();details=[]
for part in range(4):
 folder=Path(f'outputs/v11-r3-pilot64-part{part}-01');path=folder/'rollouts.jsonl';report=json.loads((folder/'report.json').read_text());assert digest(path)==report['files_sha256'][str(path)];hashes[str(path)]=digest(path)
 for record in [json.loads(l) for l in path.read_text().splitlines() if l]:
  if record['trial']!=0:continue
  counts['greedy_sources']+=1;sid=record['id'];calls=record['prediction']['tool_calls'];gold=raw[sid]['label']['tool_calls'];trace=record['trace'];events=trace['trace']
  if trace['stop_reason']!='final_text' or len(calls)>=len(gold):continue
  counts['short_final_text']+=1
  if calls!=gold[:len(calls)]:counts['short_final_text_not_exact_gold_prefix']+=1;continue
  if any('validation_error' in e or 'not_executed' in e for e in events):counts['prefix_but_invalid_or_blocked_event']+=1;continue
  backend=NativeBackend([e['model_output'] for e in events]);backend.tokenizer=tokenizer;backend.context_limit=16384
  env=runtime.ToolEnv('train',sid,root=root)
  prediction,replaytrace,_=run_sample(raw[sid],'train',root,catalog,env,backend,timeout=60,max_steps=10,max_tokens=256,controller='native',block_repeated_calls=True,min_generation_seconds=3,fewshot_bank=bank,fewshot_token_budget=2048)
  assert prediction==record['prediction'],(sid,'prediction replay mismatch')
  replay_events=replaytrace['trace'];assert len(replay_events)==len(events)==len(backend.messages)
  assert [(e.get('executed'),e.get('result')) for e in replay_events]==[(e.get('executed'),e.get('result')) for e in events]
  assistant={'role':'assistant','content':'','tool_calls':[{'id':f"call_{events[-1]['step']}_0",'type':'function','function':copy.deepcopy(gold[len(calls)])}]}
  pair=render_pair(backend.messages[-1],assistant,backend.tools[-1],tokenizer)
  assert pair['prompt_tokens']==events[-1]['prompt_tokens'],(sid,pair['prompt_tokens'],events[-1]['prompt_tokens'])
  ph,ch=textsha(pair['prompt']),textsha(pair['completion']);matches=index.get(ph,[]);target=any(m['target_sha256']==ch for m in matches)
  row={'id':sid,'actual_calls':len(calls),'gold_calls':len(gold),'terminal_generated_tokens':events[-1].get('generated_tokens'),'exact_prompt_sha256':ph,'next_call_target_sha256':ch,'matching_prompt_rows':len(matches),'matching_next_target':target,'matching_terminal_target':any(m['terminal'] for m in matches),'fits_pair_cap8072':pair['total_tokens']<=8072,'prompt_tokens':pair['prompt_tokens'],'total_tokens':pair['total_tokens'],'gold_next_tool':gold[len(calls)]['name'],'fewshot_sources_match':replaytrace['fewshot']==trace['fewshot']}
  assert row['fewshot_sources_match'],sid
  details.append(row);counts['audited_exact_gold_prefix_stops']+=1;counts['already_supervised_next_call']+=target;counts['missing_next_call_target']+=not target;counts['missing_but_pair_fits8072']+=(not target and row['fits_pair_cap8072']);counts['matching_terminal_target']+=row['matching_terminal_target'];counts['one_token_stop']+=row['terminal_generated_tokens']==1
out=Path('outputs/v11-r23-stop-coverage-cpu-01.json');assert not out.exists()
result={'time':timestamp(),'counts':dict(counts),'details':details,'input_sha256':hashes,'model_loaded':False,'scope':'Exact full-schema E5 prompt/nextgoldtarget coverage for greedy64 strict gold-prefix premature stops only;actual recorded outputs replayed in oneToolEnv each. Missing pair within cap does not prove wholetrajectory fits. No counterfactual model run,recipe change or quality claim.'}
atomic_json(out,result);print(json.dumps(result['counts']))
