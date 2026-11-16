import collections, hashlib, json, sys
from pathlib import Path
sys.path[:0] = ['scripts', 'src']
from autopilot_state import atomic_write, now
from diagnose_v10 import classify
from lifemate.data import read_jsonl, select_rows, tools_from_catalog
plan_path = Path('research/lifemate/v11-p-research37-plan.json')
plan = json.loads(plan_path.read_text())
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
assert sha(plan['taxonomy']['path']) == plan['taxonomy']['sha256']
score_path = Path('outputs/v11-p/v11-p-main-mmrquota-audio152-01.score.json')
score = json.loads(score_path.read_text())
metrics = json.loads(score_path.with_suffix('.details.json').read_text())
paths = [Path(score[k]) for k in ('control', 'candidate')]
preds = [{r['id']:r for r in read_jsonl(p)} for p in paths]
traces = [{r['id']:r for r in read_jsonl(p.with_suffix('.traces.jsonl'))} for p in paths]
details = [{r['id']:r for r in metrics[k]['details']} for k in ('control','candidate')]
root = Path('../../../Downloads/train+public_test')
rows = select_rows(root, 'train', 'outputs/dev-ab.json', 'dev-A')
catalog = tools_from_catalog(root, 'train')
ids = {r['id'] for r in rows}
assert len(ids)==152 and all(set(x)==ids for x in [*preds,*traces,*details])
for label, path in zip(('control','candidate'), paths):
    assert sha(path)==score['prediction_sha256'][label]
    assert sha(path.with_suffix('.run.json'))==score['run_sha256'][label]
    r = json.loads(path.with_suffix('.run.json').read_text())
    assert r['status']=='complete' and r['samples']==152 and r['config']['asr_model']
    if r.get('mode')=='aggregate_of_disjoint_chunks':
        combined=[]
        for part,expected in zip(r['parts'],r['part_hashes'],strict=True):
            pp=Path(part);pr=json.loads(pp.with_suffix('.run.json').read_text())
            assert sha(pp)==expected and pr['status']=='complete'
            assert pr['dataset_sha256']==sha(root/'train/train.jsonl')
            combined.extend(x['id'] for x in read_jsonl(pp))
        assert len(combined)==152 and set(combined)==ids
    else:
        assert r['dataset_sha256']==sha(root/'train/train.jsonl')
groups=collections.defaultdict(list)
transitions=collections.Counter()
cases=[]
for row in rows:
    sid=row['id']; gold=row['label']['tool_calls']
    labels=[classify(p[sid]['tool_calls'],gold,d[sid],catalog) for p,d in zip(preds,details)]
    scores=[d[sid]['score_with_recorded_timeouts'] for d in details]
    delta=scores[1]-scores[0]
    first=[]
    for t in traces:
        generation=next((e for e in t[sid]['trace'] if 'model_output' in e),{})
        first.append({k:generation.get(k) for k in ('model_output','generated_tokens','finish_reason')})
    case={'id':sid,'category_before':labels[0][0],'category_after':labels[1][0],
          'subtype_before':labels[0][1],'subtype_after':labels[1][1],
          'scores':scores,'delta_points_contribution':100*delta/152,
          'calls':[len(p[sid]['tool_calls']) for p in preds],
          'stop_reasons':[t[sid].get('stop_reason') for t in traces],
          'state_match':[d[sid]['state_match'] for d in details],
          'false_empty':[bool(gold) and not p[sid]['tool_calls'] for p in preds],
          'first_generation':first}
    cases.append(case);groups[labels[0][0]].append(case)
    transitions[(labels[0][0],labels[1][0])]+=1
summary={}
for label, cc in groups.items():
    ds=[c['delta_points_contribution'] for c in cc]
    summary[label]={'samples':len(cc),'improved':sum(d>1e-10 for d in ds),'regressed':sum(d < -1e-10 for d in ds),
                    'equal':sum(abs(d)<=1e-10 for d in ds),'contribution_points':sum(ds),
                    'candidate_fully_correct':sum(c['scores'][1]==1 for c in cc)}
assert abs(sum(g['contribution_points'] for g in summary.values())-score['paired']['delta_points'])<1e-9
assert sum(g['improved'] for g in summary.values())==score['paired']['higher']
assert sum(g['regressed'] for g in summary.values())==score['paired']['lower']
false_empty={'new':[c['id'] for c in cases if c['false_empty']==[False,True]],
             'rescued':[c['id'] for c in cases if c['false_empty']==[True,False]],
             'persistent':[c['id'] for c in cases if c['false_empty']==[True,True]]}
report={'time':now(),'plan':str(plan_path),'plan_sha256':sha(plan_path),'score_sha256':sha(score_path),'samples':152,
        'score_delta_points':score['paired']['delta_points'],'control_category_groups':summary,
        'categories_after':dict(collections.Counter(c['category_after'] for c in cases)),
        'false_empty':false_empty,'transitions':[{'before':a,'after':b,'samples':n} for (a,b),n in sorted(transitions.items())],
        'limitations':['Fixed heuristic primary labels, not causal attribution. Groups may mask secondary errors.',
                       'Mac-audio descriptive analysis; does not predict Kaggle gains. No new inference or ToolEnv replay.']}
out=Path('outputs/v11-p/research37-mmr-audio-attribution-01.json');assert not out.exists()
assert not out.with_suffix('.details.json').exists()
atomic_write(out,report);atomic_write(out.with_suffix('.details.json'),cases)
print(json.dumps(report,ensure_ascii=False))
