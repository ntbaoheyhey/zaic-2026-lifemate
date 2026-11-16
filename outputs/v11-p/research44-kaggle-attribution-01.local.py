import collections,json
from pathlib import Path
from autopilot_state import atomic_write,locked,now
from cuda_latency import digest
from diagnose_v10 import classify
from lifemate.data import read_jsonl,select_rows,tools_from_catalog,load_runtime
from lifemate.evaluate import evaluate_train
from retrieval_public_gate import load_retrieval_reference
root=Path('../../../Downloads/train+public_test');job=Path('outputs/kaggle/v11-p-retrieval-a152-01');score=job/'score-01.json'
run,reference=load_retrieval_reference(job,score,'main-mmr-quota')
source=json.loads(Path('research/lifemate/v11-p-research39-plan.json').read_text())['source']
plan={'id':'P11-Research44','time':now(),'question':'Sau khi MMR qua cổng Kaggle, nhóm lỗi nào đóng góp gain, lỗi nào còn lại và false-empty8/8 có đổi thành phần không?','trigger':'P11-178:Kaggle gain3.152673 but CI crosses0; need residual taxonomy on deployment runtime rather than extrapolating Mac.','source':source,'method':'Reuse frozen primary heuristic taxonomy and terminal152/arm; local replay for metrics only, immutable predictions; no new model, policy, threshold or public analysis.','limit_minutes':45,'criteria':'Decomposition must exactly reproduce existing score delta, wins14/losses8/ties130 and false-empty8/8; diagnostic associations only.'}
pp=Path('research/lifemate/v11-p-research44-plan.json');assert not pp.exists();atomic_write(pp,plan)
p=Path('research/lifemate/P-NOW.md');t=p.read_text();t=t.replace('- Research43 xong:','- Research44:phân rã gain/lỗi còn lại trên KaggleMMR;không tuning. Research43 xong:');p.write_text(t)
with locked('research/lifemate/p-sources.jsonl'):
 with Path('research/lifemate/p-sources.jsonl').open('a') as h:h.write(json.dumps({'time':now(),'action':'reuse_verified_primary_source','query':plan['question'],'source':source,'prior_verification':'research/lifemate/v11-p-research39-plan.json','plan':str(pp)},ensure_ascii=False)+'\n')
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A');catalog=tools_from_catalog(root,'train');runtime=load_runtime(root,'train')
arms=['main-e5','main-mmr-quota'];preds=[];traces=[];details=[];metrics={}
for arm in arms:
 p=job/'results/paired-retrieval'/f'audio152-{arm}.jsonl';pred=read_jsonl(p);trace={r['id']:r for r in read_jsonl(p.with_suffix('.traces.jsonl'))}
 m=evaluate_train(rows,pred,catalog,runtime,root,trace);preds.append({r['id']:r for r in pred});traces.append(trace);details.append({r['id']:r for r in m['details']});metrics[arm]=m
 expected=reference['retrieval']['control' if arm=='main-e5' else 'candidate']['score'];assert abs(m['score_with_recorded_timeouts']-expected)<1e-8
cases=[];groups=collections.defaultdict(list)
for row in rows:
 sid=row['id'];gold=row['label']['tool_calls'];labels=[classify(p[sid]['tool_calls'],gold,d[sid],catalog) for p,d in zip(preds,details)];scores=[d[sid]['score_with_recorded_timeouts'] for d in details]
 case={'id':sid,'categories':[v[0] for v in labels],'subtypes':[v[1] for v in labels],'scores':scores,'delta_contribution':100*(scores[1]-scores[0])/152,'false_empty':[bool(gold) and not p[sid]['tool_calls'] for p in preds],'state_match':[d[sid]['state_match'] for d in details]}
 cases.append(case);groups[labels[0][0]].append(case)
summary={k:{'samples':len(v),'contribution_points':sum(x['delta_contribution'] for x in v),'improved':sum(x['delta_contribution']>1e-10 for x in v),'regressed':sum(x['delta_contribution'] < -1e-10 for x in v)} for k,v in groups.items()}
assert abs(sum(v['contribution_points'] for v in summary.values())-reference['retrieval']['paired']['delta_points'])<1e-8
assert sum(v['improved'] for v in summary.values())==14 and sum(v['regressed'] for v in summary.values())==8
empty={name:[c['id'] for c in cases if c['false_empty']==flags] for name,flags in [('new',[False,True]),('rescued',[True,False]),('persistent',[True,True])]}
result={'time':now(),'plan':str(pp),'score_sha256':digest(score),'samples':152,'groups':summary,'categories_after':dict(collections.Counter(c['categories'][1] for c in cases)),'false_empty':empty,'delta':reference['retrieval']['paired']['delta_points'],'limitations':['Terminal Kaggle descriptive association, heuristic labels; no causal claim, no new threshold/recipe or public analysis.','Recomputed metrics for decomposition only; existing run decision and single experiment journal unchanged.']}
out=Path('outputs/v11-p/research44-kaggle-attribution-01.json');assert not out.exists();atomic_write(out,result);atomic_write(out.with_suffix('.details.json'),cases);atomic_write(out.with_suffix('.metrics.json'),metrics)
print(json.dumps(result,ensure_ascii=False))
