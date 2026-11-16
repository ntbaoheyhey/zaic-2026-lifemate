import copy,json,sys,collections
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,now
from score_mac_retrieval import digest
from lifemate.argument_repair import repair_call
from lifemate.data import select_rows,read_jsonl,tools_from_catalog,load_runtime
from lifemate.native_agent import parse_native_plan
plan_path=Path('research/lifemate/v11-p-research22-plan.json');plan=json.loads(plan_path.read_text());root=Path('../../../Downloads/train+public_test')
rules_path=Path('research/lifemate/v8-r34-rules.json');assert digest(rules_path)==plan['rules_sha256'];rules=json.loads(rules_path.read_text())
for source in plan['sources']:assert digest(source['path'])==source['sha256']
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A');ids={r['id'] for r in rows};catalog=tools_from_catalog(root,'train');runtime=load_runtime(root,'train');envs={};states={};results={}
for mode,name in plan['data'].items():
 path=Path(name);run=json.loads(path.with_suffix('.run.json').read_text());assert run['status']=='complete' and run['samples']==152
 for file,sha in run['source_sha256'].items():assert digest(Path('src/lifemate')/file)==sha
 traces={t['id']:t for t in read_jsonl(path.with_suffix('.traces.jsonl'))};assert set(traces)==ids
 scorepath=Path('outputs/v11-p/v11-p-main-quota-'+mode+'152-01'+('.score-details.json' if mode=='gold' else '.score.details.json'))
 details={d['id']:d for d in json.loads(scorepath.read_text())['control']['details']};assert set(details)==ids
 cases=[];proposals=0;parse_errors=[];generations=0;changes=collections.Counter()
 for sid,t in traces.items():
  outputs={}
  for e in t['trace']:
   if 'model_output' in e:\n    key=e['step'];value=e['model_output'];assert key not in outputs or outputs[key]==value;outputs[key]=value
  changed=[]
  for step,output in outputs.items():
   generations+=1
   try: actions,_=parse_native_plan(output,catalog)
   except (ValueError,TypeError) as exc:
    parse_errors.append({'id':sid,'step':step,'error':type(exc).__name__});continue
   for index,action in enumerate(actions):
    proposals+=1
    if sid not in envs:
     envs[sid]=runtime.ToolEnv('train',sid,root=root);states[sid]=copy.deepcopy(envs[sid].get_state())
    revised=repair_call(action,catalog,states[sid],rules,enabled=True)
    if revised!=action:
     fields=[k for k in set(action['arguments'])|set(revised['arguments']) if action['arguments'].get(k)!=revised['arguments'].get(k)]
     changes[action['name']]+=1
     changed.append({'step':step,'proposal_index':index,'tool':action['name'],'fields':fields,'before':action['arguments'],'after':revised['arguments']})
  if changed:
   d=details[sid];before=d['score_with_recorded_timeouts'];assert 0<=before<=1
   cases.append({'id':sid,'score_before':before,'perfect_recovery_upper_bound_points':100*(1-before)/152,'changes':changed})
 results[mode]={'samples':152,'generation_outputs':generations,'all_parsed_proposals':proposals,'parse_errors':parse_errors,'touched_samples':len(cases),'changed_proposals':sum(changes.values()),'changed_by_tool':dict(changes),'conditional_max_gain_points':sum(c['perfect_recovery_upper_bound_points'] for c in cases),'cases':cases,'input_hashes':{str(path):digest(path),str(path.with_suffix('.traces.jsonl')):digest(path.with_suffix('.traces.jsonl')),str(scorepath):digest(scorepath)}}
for sid,env in envs.items():assert env.get_tool_calls()==[] and env.get_state()==states[sid]
out=Path('outputs/v11-p/research22-repair-support-01.json');assert not out.exists()
report={'time':now(),'plan':str(plan_path),'plan_sha256':digest(plan_path),'script_sha256':digest(__file__),'results':results,'ToolEnv_created':len(envs),'calls_executed':0,'model_loaded':False,'assumption':'Untouched samples preserve baseline model trajectory; the observed-support bound does not constrain arbitrary numerical/timing drift or unseen stochastic behavior.','limitations':['Includes unexecuted parsed suffixes as conservative overapproximation. Parser errors cannot reach repair.','Changing an argument can alter future prompt even if tool result identical.','No gate change or cancellation of scheduled live P4 screen.']}
atomic_write(out,report)
print(json.dumps({mode:{k:v for k,v in result.items() if k not in ['cases','input_hashes','parse_errors']} for mode,result in results.items()}))
