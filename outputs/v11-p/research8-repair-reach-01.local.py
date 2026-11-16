import copy, hashlib, json, subprocess, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path[:0]=['src','scripts']
from diagnose_runs import paired_bootstrap
from diagnose_v10 import classify
from research_postprocess import replay, repair_call as research_repair
from lifemate.argument_repair import repair_call
from lifemate.data import load_runtime,read_jsonl,select_rows,tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json
out=Path('outputs/v11-p/research8-repair-reach-01.json');assert not out.exists()
root=Path('../../../Downloads/train+public_test')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
rulespath=Path('research/lifemate/v8-r34-rules.json');rules=json.loads(rulespath.read_text())
assert sha(rulespath)=='f8d173bb3d0c6bd2319110be8d8c3f8ab852cd784eb43c4f21dd718087fc8343'
assert sha('scripts/research_postprocess.py')=='fa0caf22d3549a3062b6389a11eb5afdf6d78d5810a93d0eda8f85d8cff3af30'
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A');rowmap={r['id']:r for r in rows}
catalog=tools_from_catalog(root,'train');runtime=load_runtime(root,'train')
report={'id':'research8-repair-reach-01','time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'kind':'fixed-rule CPU replay and reach audit','rules_sha256':sha(rulespath),'source_sha256':sha(__file__),'arms':{},'limitations':['Replay freezes later LLM decisions; not live quality, latency or a rejection gate','No thresholds/rules chosen on dev-A; prior P4 live screen remains after P2','Audit of executed calls excludes unexecuted proposals rejected before repair']}
for name,path in [('main-e5-gold','outputs/v10-d/main-gold152-01.jsonl'),('main-bm25-gold','outputs/v11-p/v11-p-main-bm25-gold152-01.jsonl'),('main-e5-audio','outputs/v10-d/main-audio152-01.jsonl')]:
 p=Path(path);preds=read_jsonl(p);traces={t['id']:t for t in read_jsonl(p.with_suffix('.traces.jsonl'))}
 assert {r['id'] for r in preds}==set(rowmap)
 run=json.loads(p.with_suffix('.run.json').read_text());assert run['status']=='complete' and run['samples']==152
 original=evaluate_train(rows,preds,catalog,runtime,root,traces);details={r['id']:r for r in original['details']}
 changed=[];replayed=[];wrong=0;wrong_touched=0;repaired_calls=Counter();schema_rejections=sum(d['schema_rejections'] for d in details.values())
 for pred in preds:
  row=rowmap[pred['id']];category=classify(pred['tool_calls'],row['label']['tool_calls'],details[pred['id']],catalog)[0]
  wrong+=category=='wrong_argument'
  transformed=replay(row,pred,catalog,runtime,root,rules,repair=True,reads=False);replayed.append(transformed)
  if transformed['tool_calls']!=pred['tool_calls']:
   changed.append({'id':pred['id'],'category':category,'before':pred['tool_calls'],'after':transformed['tool_calls']});wrong_touched+=category=='wrong_argument'
   for a,b in zip(pred['tool_calls'],transformed['tool_calls'],strict=True):
    if a!=b:repaired_calls[a['name']]+=1
 scored=evaluate_train(rows,replayed,catalog,runtime,root,traces)
 parity=all(d['hash_valid'] for d in scored['details']);assert parity
 report['arms'][name]={'source':path,'prediction_sha256':sha(p),'run_sha256':sha(p.with_suffix('.run.json')),'samples':len(preds),'changed_call_samples':len(changed),'changed_calls_by_tool':dict(repaired_calls),'wrong_argument_samples':wrong,'wrong_argument_samples_touched':wrong_touched,'schema_rejections':schema_rejections,'control_score':original['score_with_recorded_timeouts'],'replay_score':scored['score_with_recorded_timeouts'],'paired':paired_bootstrap(original,scored,repeats=10000,seed=2026),'valid_hashes':parity,'changes':changed}
atomic_json(out,report)
print(json.dumps({name:{k:v for k,v in x.items() if k not in ['changes','prediction_sha256','run_sha256']} for name,x in report['arms'].items()},ensure_ascii=False))
