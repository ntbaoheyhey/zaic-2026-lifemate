import collections,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from diagnose_v10 import classify
from lifemate.data import read_jsonl,select_rows,tools_from_catalog
from lifemate.run_io import atomic_json
root=Path('../../../Downloads/train+public_test')
base=Path('outputs/v11-p/v11-p-main-bm25-gold152-01')
report=json.loads(base.with_suffix('.score.json').read_text());scores=json.loads(base.with_suffix('.score-details.json').read_text())
rows={r['id']:r for r in select_rows(root,'train','outputs/dev-ab.json','dev-A')};catalog=tools_from_catalog(root,'train')
examples={r['id']:r for r in read_jsonl('outputs/e5-fewshot-bank-v4-02/examples.jsonl')}
def leaves(value,path=''):
 if isinstance(value,dict):return [x for k,v in value.items() for x in leaves(v,path+'/'+k)]
 if isinstance(value,list):return [x for v in value for x in leaves(v,path+'/*')]
 return [(path,json.dumps(value,ensure_ascii=False,sort_keys=True))]
def slots(call):return {(call['name'],k,v) for k,v in leaves(call['arguments'])}
allcounts=collections.Counter(x for ex in examples.values() for m in ex['messages'] for tc in m.get('tool_calls',[]) for c in [tc['function']] for x in slots(c))
results={};details={}
for arm in ['control','candidate']:
 preds={r['id']:r for r in read_jsonl(report[arm])};traces={r['id']:r for r in read_jsonl(Path(report[arm]).with_suffix('.traces.jsonl'))};metrics={r['id']:r for r in scores[arm]['details']}
 counts=collections.Counter();records=[]
 for sid,row in rows.items():
  pred=preds[sid]['tool_calls'];gold=row['label']['tool_calls'];category=classify(pred,gold,metrics[sid],catalog)[0]
  if category!='wrong_argument':continue
  counts['wrong_argument_samples']+=1
  goldslots={x for c in gold for x in slots(c)};goldnames={c['name'] for c in gold}
  turns=traces[sid]['fewshot']['turns'];demoids=turns[0]['source_ids'] if turns else []
  demoslots={x for i in demoids for m in examples[i]['messages'] for tc in m.get('tool_calls',[]) for c in [tc['function']] for x in slots(c)}
  mismatches={x for c in pred if c['name'] in goldnames for x in slots(c) if x not in goldslots}
  matches=sorted(mismatches&demoslots);counts['exact_mismatched_leaves']+=len(mismatches);counts['demo_equal_mismatched_leaves']+=len(matches);counts['samples_with_demo_equal_mismatch']+=bool(matches)
  records.append({'id':sid,'mismatched_leaves':len(mismatches),'demo_equal_mismatches':[{'tool':t,'path':p,'value':json.loads(v),'bank_frequency':allcounts[(t,p,v)]} for t,p,v in matches]})
 results[arm]=dict(counts);details[arm]=records
result={'source':str(base.with_suffix('.score.json')),'groups':results,'details':details,'selection':'All heuristic wrong_argument samples; exact type-sensitive scalar leaves matched only at same tool+argument path. No threshold/tuning or model invocation.','limitation':'Association only: shared/common values and valid fuzzy matches can coincide; exact mismatched leaves are not unique causal errors or proof of copying. Existing actual trajectories remain fixed.','hypothesis_source':'https://aclanthology.org/2022.emnlp-main.759/ (Min etal2022; demonstrations affect label-space/format in classification, not causal evidence of LifeMate copying)'}
out=Path('outputs/v11-p/demo-argument-overlap-01.json');assert not out.exists();atomic_json(out,result);print(json.dumps(results))
