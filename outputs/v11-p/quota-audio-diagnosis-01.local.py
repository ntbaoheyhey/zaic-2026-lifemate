import collections,hashlib,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from diagnose_v10 import classify
from diagnose_runs import effective
from lifemate.data import read_jsonl,select_rows,tools_from_catalog
from lifemate.run_io import atomic_json
root=Path('../../../Downloads/train+public_test')
base=Path('outputs/v11-p/v11-p-main-quota-audio152-01')
score=json.loads(base.with_suffix('.score.json').read_text());assert score['source_verified'] and score['mode']=='audio' and score['paired']['samples']==152
rows={r['id']:r for r in select_rows(root,'train','outputs/dev-ab.json','dev-A')}
catalog=tools_from_catalog(root,'train')
metrics=json.loads(base.with_suffix('.score.details.json').read_text())
preds={k:{r['id']:r for r in read_jsonl(score[k])} for k in ['control','candidate']}
details={k:{r['id']:r for r in metrics[k]['details']} for k in metrics}
traces={r['id']:r for r in read_jsonl(base.with_suffix('.traces.jsonl'))}
examples={r['id']:r for r in read_jsonl('outputs/e5-fewshot-bank-v4-02/examples.jsonl')}
labels={};groups=collections.defaultdict(lambda:{'samples':0,'gain':0,'loss':0,'delta_contribution':0.0})
transitions=collections.Counter();candidate_groups=collections.Counter();empty=[]
for sid,row in rows.items():
 gold=row['label']['tool_calls'];cats={k:classify(preds[k][sid]['tool_calls'],gold,details[k][sid],catalog)[0] for k in preds}
 transitions[(cats['control'],cats['candidate'])]+=1;candidate_groups[cats['candidate']]+=1
 a,b=effective(details['control'][sid]),effective(details['candidate'][sid]);delta=b-a
 g=groups[cats['control']];g['samples']+=1;g['gain']+=delta>0;g['loss']+=delta<0;g['delta_contribution']+=delta*100/len(rows)
 if gold and not preds['candidate'][sid]['tool_calls']:
  trace=traces[sid];turns=trace['fewshot']['turns'];ids=turns[0]['source_ids'] if turns else []
  events=[e for e in trace['trace'] if 'model_output' in e]
  empty.append({'id':sid,'control_category':cats['control'],'control_score':a,'demos':len(ids),'empty_demos':sum(not examples[i]['actual_calls'] for i in ids),'finish_reasons':list({e.get('finish_reason') for e in events}),'decoded_outputs':[e['model_output'] for e in events],'stop_reason':trace['stop_reason']})
report={'source':str(base.with_suffix('.score.json')),'groups_by_control':dict(groups),'candidate_group_counts':dict(candidate_groups),'transitions':[{'from':a,'to':b,'samples':n} for (a,b),n in sorted(transitions.items())],'false_empty_cases':empty,'false_empty_by_demo_empty_count':dict(collections.Counter(e['empty_demos'] for e in empty)),'false_empty_regressed':sum(e['control_category']!='false_empty' for e in empty),'false_empty_retained':sum(e['control_category']=='false_empty' for e in empty),'limitation':'Posthoc descriptive heuristic labels; categories are not causal; no policy/threshold/model selection. Source Rubin etal2022 and Min etal2022 in P11-004/011 support retrieval investigation only.'}
assert abs(sum(g['delta_contribution'] for g in groups.values())-score['paired']['delta_points'])<1e-9
out=Path('outputs/v11-p/quota-main-audio-diagnosis-01.json');assert not out.exists();atomic_json(out,report)
print(json.dumps({k:v for k,v in report.items() if k not in ['transitions','false_empty_cases']},ensure_ascii=False))
