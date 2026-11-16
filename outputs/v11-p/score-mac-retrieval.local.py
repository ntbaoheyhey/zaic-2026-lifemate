import hashlib,json,sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path[:0]=['src','scripts']
from diagnose_runs import paired_bootstrap
from lifemate.data import load_runtime,read_jsonl,select_rows,tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json

candidate=Path(sys.argv[1]);mode=sys.argv[2]
assert mode in {'gold','audio'}
root=Path('../../../Downloads/train+public_test')
control=Path(f'outputs/v10-d/main-{mode}152-01.jsonl')
out=candidate.with_suffix('.score.json')
assert not out.exists()
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def metadata(path):
    run=json.loads(path.with_suffix('.run.json').read_text())
    assert run['status']=='complete' and run['samples']==152
    if run['mode']=='aggregate_of_disjoint_chunks':
        dates=set()
        for name,expected_hash in zip(run['parts'],run['part_hashes'],strict=True):
            p=Path(name);assert sha(p)==expected_hash
            part=json.loads(p.with_suffix('.run.json').read_text())
            assert part['status']=='complete'
            assert part['source_sha256']==run['source_sha256'] and part['models']==run['models']
            dates.add(datetime.fromisoformat(part['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date().isoformat())
    else:
        dates={datetime.fromisoformat(run['created_at']).astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date().isoformat()}
    assert len(dates)==1
    return run,dates
a,ad=metadata(control);b,bd=metadata(candidate)
assert ad==bd and len(ad)==1,(ad,bd)
assert a['source_sha256']==b['source_sha256'] and a['models']==b['models']
cfgA={k:v for k,v in a['config'].items() if k not in {'output','fewshot_provenance'}}
cfgB={k:v for k,v in b['config'].items() if k not in {'output','fewshot_provenance'}}
assert cfgA==cfgB
assert cfgA['backend']=='mlx' and cfgA['timeout']==60 and cfgA['partition']=='dev-A'
assert bool(cfgA['asr_model'])==(mode=='audio')
assert cfgA['transcripts'] is None
assert all(b['config']['fewshot_provenance'][k]==v for k,v in a['config']['fewshot_provenance'].items())
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A')
expected={r['id'] for r in rows};assert len(expected)==152
catalog=tools_from_catalog(root,'train');runtime=load_runtime(root,'train')
scores={};traces={}
for label,path in [('control',control),('candidate',candidate)]:
    preds=read_jsonl(path);ts=read_jsonl(path.with_suffix('.traces.jsonl'))
    assert {r['id'] for r in preds}==expected=={r['id'] for r in ts}
    traces[label]=ts
    scores[label]=evaluate_train(rows,preds,catalog,runtime,root,{r['id']:r for r in ts})
    assert scores[label]['missing_predictions']==0 if 'missing_predictions' in scores[label] else True
pair=paired_bootstrap(scores['control'],scores['candidate'],repeats=10000,seed=2026)
def aggregate(label):
    score=scores[label];details=score['details']
    return {**{k:score[k] for k in ['samples','score','score_with_recorded_timeouts','timeouts','execution_errors','state_match_rate']},
            'false_empty':sum(d['predicted_calls']==0 and d['gold_calls']>0 for d in details),
            'true_empty_correct':sum(d['predicted_calls']==d['gold_calls']==0 and not d['timed_out'] and not d['execution_error'] for d in details),
            'schema_rejections':sum(d['schema_rejections'] for d in details),
            'invalid_hashes':sum(not d['hash_valid'] for d in details),
            'elapsed_over30':sum(t.get('elapsed_seconds',0)>30 for t in traces[label])}
arms={k:aggregate(k) for k in scores}
provenance=b['config']['fewshot_provenance']
arm={'quota':'main-quota','anchor':'main-anchor'}.get(provenance.get('v11_policy'),'main-bm25')
assert provenance.get('retrieval')=='bm25_request_history_v1'
qualification={'platform':'mac-mlx','partition':'dev-A','input_mode':mode,'control_id':'main-e5','samples':152,'source_verified':True,'delta_points':pair['delta_points'],'ci95':pair['ci95'],'false_empty_candidate':arms['candidate']['false_empty'],'false_empty_control':arms['control']['false_empty']}
gold_pass=pair['delta_points']>=1
audio_pass=pair['delta_points']>0 and pair['ci95'][0]>-.5 and qualification['false_empty_candidate']<=qualification['false_empty_control']+2
result={'arm':arm,'mode':mode,'same_day':sorted(ad),'control':str(control),'candidate':str(candidate),'source_verified':True,'scorer_sha256':sha(__file__),'run_sha256':{'control':sha(control.with_suffix('.run.json')),'candidate':sha(candidate.with_suffix('.run.json'))},'prediction_sha256':{'control':sha(control),'candidate':sha(candidate)},'scores':arms,'paired':pair,'gold_to_audio_pass':gold_pass if mode=='gold' else None,'audio_to_kaggle_pass':audio_pass if mode=='audio' else None,'qualification':{arm:qualification},'decision':('advance-audio' if gold_pass else 'reject-gold') if mode=='gold' else ('qualifies-kaggle' if audio_pass else 'reject-audio'),'limitation':'MacMLX4bit/diagnostic60s only; no BEST promotion or CUDA latency inference.'}
atomic_json(out,result)
atomic_json(candidate.with_suffix('.score-details.json'),scores)
if mode=='audio':atomic_json(candidate.with_suffix('.qualification.json'),result['qualification'])
print(json.dumps(result,ensure_ascii=False))
