import collections,hashlib,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import atomic_write,now
from lifemate.data import read_jsonl,select_rows
from lifemate.fewshot import FewShotBank

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan=Path('research/lifemate/v11-p-research39-plan.json')
scorepath=Path('outputs/v11-p/v11-p-main-mmrquota-audio152-01.score.json')
score=json.loads(scorepath.read_text())
priorpath=Path('outputs/v11-p/research37-mmr-audio-attribution-01.details.json')
prior={x['id']:x for x in json.loads(priorpath.read_text())}
rows=select_rows(Path('../../../Downloads/train+public_test'),'train','outputs/dev-ab.json','dev-A')
bank=FewShotBank('outputs/e5-fewshot-bank-v4-02','outputs/splits.json');demos={x['id']:x for x in bank.examples}
ids={r['id'] for r in rows};assert len(ids)==152 and ids==set(prior)
cases=[]
for label,categorykey in [('control','category_before'),('candidate','category_after')]:
    path=Path(score[label]);assert sha(path)==score['prediction_sha256'][label]
    assert sha(path.with_suffix('.run.json'))==score['run_sha256'][label]
    run=json.loads(path.with_suffix('.run.json').read_text());assert run['status']=='complete' and run['config']['asr_model']
    assert run['samples']==152
    data_path=Path('../../../Downloads/train+public_test/train/train.jsonl')
    if run['mode']=='aggregate_of_disjoint_chunks':
        combined=[]
        for part, expected in zip(run['parts'],run['part_hashes'],strict=True):
            pp=Path(part); pr=json.loads(pp.with_suffix('.run.json').read_text())
            assert sha(pp)==expected and pr['status']=='complete'
            assert pr['dataset_sha256']==sha(data_path)
            combined.extend(x['id'] for x in read_jsonl(pp))
        assert len(combined)==152 and set(combined)==ids
    else:
        assert run['dataset_sha256']==sha(data_path)
    assert all(run['config']['fewshot_provenance'][k]==v for k,v in bank.pin.items())
    preds={x['id']:x for x in read_jsonl(path)};traces={x['id']:x for x in read_jsonl(path.with_suffix('.traces.jsonl'))}
    assert set(preds)==set(traces)==ids
    for row in rows:
        sid=row['id'];gold={c['name'] for c in row['label']['tool_calls']};pred={c['name'] for c in preds[sid]['tool_calls']}
        fs=traces[sid].get('fewshot',{});turns=fs.get('turns',[])
        selected=turns[0]['source_ids'] if turns else []
        assert all(i in demos for i in selected)
        exposed=set().union(*(set(demos[i]['tool_names']) for i in selected))
        missing=gold-pred;wrong=pred-gold
        cases.append({'id':sid,'arm':label,'primary_category':prior[sid][categorykey],
                      'candidate_wrong_tool_group':prior[sid]['category_after']=='wrong_tool',
                      'required':len(gold),'required_covered':len(gold&exposed),
                      'missing_required':len(missing),'missing_required_in_demos':len(missing&exposed),
                      'wrong_predicted':len(wrong),'wrong_predicted_in_demos':len(wrong&exposed),
                      'first_turn_demos':len(selected),'all_required_covered':gold<=exposed,
                      'some_missing_absent_from_demos':bool(missing-exposed),
                      'some_wrong_exposed':bool(wrong&exposed),
                      'demo_selection_shrank_later':any(t['source_ids']!=selected for t in turns[1:])})

def aggregate(cc):
    numeric=['required','required_covered','missing_required','missing_required_in_demos','wrong_predicted','wrong_predicted_in_demos']
    boolean=['all_required_covered','some_missing_absent_from_demos','some_wrong_exposed','demo_selection_shrank_later']
    return {'samples':len(cc),**{k:sum(c[k] for c in cc) for k in numeric+boolean}}
summary={}
for arm in ['control','candidate']:
    a=[c for c in cases if c['arm']==arm]
    summary[arm]={'all152':aggregate(a),'own_wrong_tool_group':aggregate([c for c in a if c['primary_category']=='wrong_tool']),
                  'same40_mmr_wrong_tool_cases':aggregate([c for c in a if c['candidate_wrong_tool_group']])}
assert summary['candidate']['own_wrong_tool_group']['samples']==40
assert summary['control']['own_wrong_tool_group']['samples']==53
report={'time':now(),'plan_sha256':sha(plan),'score_sha256':sha(scorepath),'prior_taxonomy_sha256':sha(priorpath),
        'bank_pin':bank.pin,'summaries':summary,'limitations':['Tool-name set coverage does not measure arguments/order/multiplicity.','First-turn demos; later context truncation separately counted.','Descriptive associations only. Wrong tool in demos is not evidence of copying; absent correct tool is not proof of cause.','No partial audio scoring, model run, ToolEnv or parameter changes.']}
out=Path('outputs/v11-p/research39-mmr-audio-tool-support-01.json');assert not out.exists() and not out.with_suffix('.details.json').exists()
atomic_write(out,report);atomic_write(out.with_suffix('.details.json'),cases)
print(json.dumps(summary))
