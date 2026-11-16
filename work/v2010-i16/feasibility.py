"""Use prior exact replay receipts; build new canonical preference pairs only."""
import base64,collections,copy,datetime,hashlib,json,sys
from pathlib import Path
repo=Path.cwd();code=repo/'.worktrees/train';sys.path[:0]=[str(code/'scripts'),str(code/'src')]
from v2010_prepare import unmask
from v20_train_core import render_trajectory
from transformers import AutoTokenizer
from lifemate.data import make_input,read_jsonl,tools_from_catalog
from v20_prepare_g0 import whole_messages
root=Path('/Users/bao/Downloads/train+public_test')
out=repo/'work/v2010-i16';assert not (out/'report.json').exists()
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
parent=repo/'outputs/kaggle/v20-i12-rejection-b-01/collected'
plan_path=repo/'kaggle/jobs/v20-i12-rejection-b-01/plan.local.json';plan=load(plan_path)
config=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
collection=load(parent/'collection.json')
provenance=load(parent/'input-provenance.json')
assert provenance['plan_sha256']==sha(plan_path) and provenance['file_pins']==plan['pins']
assert provenance['adapter_sha256']==plan['adapter_sha256']
paths=[repo/'outputs/handoff/v20/i12-rejection-b-01-verdict/attempts.json',repo/'outputs/handoff/v20/g1-manifest-01/manifest.json',repo/'outputs/handoff/v20/g1-manifest-01/messages.jsonl',plan_path,parent/'collection.json']
pins={str(p.relative_to(repo)):sha(p) for p in paths}
old=load(repo/'work/v208-i14-preference/report.json')
assert all(sha(repo/path)==pin for path,pin in old['input_sha256'].items())
manifest=load(paths[1]);assert sha(paths[2])==manifest['messages_sha256']
blocked=set(manifest['excluded_ancestry'])|set(config['excluded_ancestry'])
positive={r['id']:unmask(r) for r in read_jsonl(paths[2]) if r['kind']=='gold' and r['id'] in config['source_ids']}
assert len(positive)==100
raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl') if r['id'] in positive}
catalog=tools_from_catalog(root,'train')
tokenizer=AutoTokenizer.from_pretrained(repo/'outputs/handoff/v20/qwen3-tokenizer',local_files_only=True)
assert hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()==plan['template_sha256']
traces={};predictions={}
for trial in range(1,5):
 for suffix,target in [('.jsonl',predictions),('.traces.jsonl',traces)]:
  p=parent/'probe'/f'trial-{trial}{suffix}'
  assert sha(p)==collection['files_sha256'][str(p.relative_to(parent))]
  pins[str(p.relative_to(repo))]=sha(p)
  for row in read_jsonl(p):target[row['id'],trial]=row
reject=collections.Counter();pairs=[];seen=set();lengths=[]
valid_reasons={'full_final_state_mismatch','requested_writes_mismatch','call_score_below_one'}
for a in load(paths[0]):
 if a['accepted']:continue
 sid,trial=a['id'],a['trial'];t=traces[sid,trial];p=predictions[sid,trial];gold=positive[sid]
 assert sid not in blocked and gold.get('parent_id') not in blocked
 if a.get('replay_matches') is not True or a.get('score',1)>=1 or not set(a['reasons'])<=valid_reasons:
  reject['no_clean_complete_replay']+=1;continue
 assert not any(t.get(k) for k in ('timed_out','execution_error','watchdog_fired'))
 assert t['stop_reason'] in ('final_text','ask_missing_info')
 events=[e for e in t['trace'] if 'executed' in e]
 assert [e['executed'] for e in events]==p['tool_calls']
 assert not any(e.get('validation_error') or e.get('error') or e.get('not_executed') for e in t['trace'])
 assert all(e['finish_reason']=='stop' for e in t['trace'])
 assert all(e['result'].get('ok') is True and e['result'].get('done') is not False for e in events)
 trajectory={'item':make_input(raw[sid],'train'),'steps':[{'action':e['executed'],'result':e['result']} for e in events]}
 messages,tools,first=whole_messages(trajectory,catalog)
 assert first==gold['first_current_message'] and tools==gold['tools'] and messages[:first]==gold['messages'][:first]
 content=json.dumps([sid,messages],sort_keys=True,ensure_ascii=False)
 key=hashlib.sha256(content.encode()).hexdigest()
 if key in seen:reject['duplicate_canonical_trajectory']+=1;continue
 if messages==gold['messages']:reject['identical_canonical_pair']+=1;continue
 try:
  chosen=render_trajectory(gold['messages'],gold['tools'],tokenizer)
  rejected=render_trajectory(messages,tools,tokenizer)
 except ValueError as error:
  reject['native_serialization_'+str(error)]+=1;continue
 seen.add(key)
 chosen_calls=[c['function'] for m in gold['messages'][first:] for c in m.get('tool_calls',[])]
 assert chosen_calls==raw[sid]['label']['tool_calls']
 pair={'id':f'i16-{sid}-k{trial}','parent_id':sid,'trial':trial,'tools':tools,'chosen':gold['messages'],'rejected':messages,'first_current_message':first,'negative_score':a['score'],'negative_full_state_matches':a['full_state_matches'],'negative_reasons':a['reasons'],'negative_replay_verified_by':'i12-rejection-b-01-verdict/attempts.json','canonicalized':True,'on_policy_pair':False,'chosen_tokens':len(chosen['input_ids']),'rejected_tokens':len(rejected['input_ids']),'chosen_current_calls':len(chosen_calls),'rejected_current_calls':len(p['tool_calls']),'chosen_current_has_ask':any(c['name']=='sys.ask_missing_info' for c in chosen_calls),'rejected_current_has_ask':any(c['name']=='sys.ask_missing_info' for c in p['tool_calls'])}
 pairs.append(pair);lengths.extend((pair['chosen_tokens'],pair['rejected_tokens']))
parents=sorted({p['parent_id'] for p in pairs})
audit=sorted(pairs,key=lambda p:hashlib.sha256(('v2010-i16-audit:'+p['id']).encode()).hexdigest())[:20]
with (out/'pairs.jsonl').open('x') as stream:
 for pair in pairs:stream.write(json.dumps(pair,ensure_ascii=False)+'\n')
with (out/'audit.json').open('x') as stream:json.dump(audit,stream,ensure_ascii=False,indent=2)
report={'time':datetime.datetime.now().astimezone().isoformat(),'initiative':'I16','status':'AWAIT_MANUAL_AUDIT' if len(parents)>=30 else 'FAIL_CPU_DIVERSITY','paired_parents':len(parents),'pairs':len(pairs),'minimum_parents':30,'maximum_tokens':max(lengths,default=0),'mean_pair_total_tokens':sum(lengths)/max(1,len(pairs)),'heldout_ancestry_overlap':0,'reused_exact_replay':True,'new_environment_replays':0,'new_rollouts':0,'gpu_hours':0,'canonicalized_pairs':True,'on_policy_pairs':False,'chosen_no_call_pairs':sum(p['chosen_current_calls']==0 for p in pairs),'chosen_ask_pairs':sum(p['chosen_current_has_ask'] for p in pairs),'negative_no_call_pairs':sum(p['rejected_current_calls']==0 for p in pairs),'exclusions':dict(reject),'pairs_sha256':sha(out/'pairs.jsonl'),'audit_sha256':sha(out/'audit.json'),'input_sha256':pins,'training_eligible':False,'g3_recipe_eligible':False,'parent_ids':parents}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('parent_ids','input_sha256')}))
