"""Scan existing I22 audio calls against prior observations; never replay altered state."""
import copy,hashlib,json,sys
from pathlib import Path
from datetime import datetime
sys.path[:0]=['scripts','src']
from lifemate.data import tools_from_catalog
from lifemate.visible_grounding import ENTITY_KEYS,input_sources,repair_visible_call
root=Path('/Users/bao/Downloads/train+public_test')
source=Path('outputs/kaggle/v20-i22-heldout-01/collected/A152.traces.jsonl')
rows=[json.loads(line) for line in source.read_text().splitlines()]
raw={r['id']:r for r in map(json.loads,(root/'train/train.jsonl').read_text().splitlines())}
catalog=tools_from_catalog(root,'train')
changes=[];executed=0
for row in rows:
 sources=input_sources(raw[row['id']])[1:]
 step=None;visible=[];pending=[]
 for event in row.get('trace',[]):
  if event.get('step')!=step:
   sources.extend(pending);pending=[];visible=list(sources);step=event.get('step')
  call=event.get('executed');result=event.get('result')
  if not isinstance(call,dict):continue
  executed+=1;tool=copy.deepcopy(catalog[call['name']]);app=tool.get('app',call['name'].split('.')[0])
  props=tool.get('parameters',{}).get('properties',{})
  # Entity names and schema enums only. Free text, IDs, numbers and dates are out of scope.
  tool['parameters']['properties']={k:v for k,v in props.items() if k in ENTITY_KEYS or 'enum' in v}
  revised,repairs=repair_visible_call(call,{call['name']:tool},[(a,v) for a,v in visible if a in {None,app}])
  if repairs:changes.append({'id':row['id'],'step':step,'call':call,'repaired':revised,'repairs':repairs,'original_result':result,'reported_error':isinstance(result,dict) and (result.get('ok') is False or bool(result.get('error')))})
  if result is not None:pending.append((app,result))
report={'time':datetime.now().astimezone().isoformat(),'source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'samples':len(rows),'executed_calls':executed,'changed_calls':len(changes),'changed_samples':len({r['id'] for r in changes}),'explicit_error_calls_changed':sum(r['reported_error'] for r in changes),'rule':'Existing visible-name unique_repair: normalize Vietnamese accents/case; <=1 edit and <=20%; short strings require normalized equality; exactly one candidate. Names and schema enums from prior same-app observations only; no future result, ToolEnv state, gold label or prediction rewrite.','qualifies_for_single_A152':len(changes)>=5,'new_inference':False,'counterfactual_score_claimed':False,'changes':changes}
p=Path('work/v21/entity-scan.json');assert not p.exists();p.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='changes'}))
