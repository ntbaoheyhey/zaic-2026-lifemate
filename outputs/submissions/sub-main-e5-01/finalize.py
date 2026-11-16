import hashlib,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from kaggle_ops import cli,record,update,now
from cuda_latency import digest
from submission_entrypoint import validate_predictions
from lifemate.run_io import atomic_json
job=sys.argv[1];path=Path('outputs/kaggle')/job;out=path/'results'
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
c=next(c for c in claims if c['session']=='S' and c['job']==job)
assert 'Status.COMPLETE' in c['last_remote_status']
deploy=json.loads((path/'run.json').read_text());run=json.loads((out/'predictions.run.json').read_text());summary=json.loads((out/'predictions.summary.json').read_text());receipt=json.loads((out/'sub-main-e5-summary.json').read_text());package=json.loads((out/'package.json').read_text())
rows=[json.loads(l) for l in (out/'predictions.jsonl').read_text().splitlines()]
traces=[json.loads(l) for l in (out/'predictions.traces.jsonl').read_text().splitlines()]
sel=deploy['selection'];pins=deploy['pins'];ids=[r['id'] for r in rows]
assert run['status']=='complete' and run['samples']==len(rows)==sel['samples']
assert len(set(ids))==len(ids)
assert hashlib.sha256('\n'.join(ids).encode()).hexdigest()==run['selection_sha256']==sel['selection_sha256']
assert run['dataset_sha256']==sel['dataset_sha256'] and run['config']['split']=='public_test'
assert run['mode']=='live-audio-test' and run['transcripts_sha256'] is None
assert digest(out/'package.json')==pins['package_sha256']==run['config']['package_sha256']
assert package==json.loads((path/'expected-package.json').read_text())
assert package['files_sha256']==run['source_sha256']
assert run['config']['device']==pins['runtime'] and run['config']['controller']==deploy['config']==package['config']
assert receipt['pins']==pins and receipt['samples']==len(rows) and receipt['gate_passed'] is False
assert receipt['make_submission']['status']=='PASS' and receipt['make_submission']['do_nothing_fills']==0 and receipt['validate_submission']['status']=='PASS'
assert summary['samples']==len(rows) and summary['execution_errors']==summary['uncertain_tool_calls']==0
assert run['models']['llm']['tensor_elements_conservative']==4539265536
assert sum(m['tensor_elements_conservative'] for m in run['models'].values())<6000000000
for key,folder in [('llm',package['model_directory']),('asr',package['asr_directory'])]:
 assert run['models'][key]['files_sha256']=={n.removeprefix(folder+'/'):v for n,v in package['files_sha256'].items() if n.startswith(folder+'/')}
assert validate_predictions(rows,traces,ids)['unknown_state_hashes']==0
assert all(t['watchdog_seconds']==30 and t['watchdog_kind']=='spawn-process-sigkill' and not t.get('execution_error') and t.get('pending_tool_call') is None for t in traces)
actual_pip={line.lower().replace('_','-') for line in (out/'requirements-measured.txt').read_text().splitlines()}
expected_pip={line.lower().replace('_','-') for line in Path('outputs/release/pipeline-01/runtime-requirements.txt').read_text().splitlines()}
assert expected_pip <= actual_pip, 'Frozen pipeline pip versions differ'
q=cli(c['account'],['quota','--format','json']);record(job,'quota-after.json',q)
remaining=float(next(x['remaining'] for x in json.loads(q['stdout']) if x['resource']=='GPU').rstrip('h'))
hours=round(c['quota_remaining_at_claim']-remaining,2);assert hours>=0
result={'id':job,'session':'S','account':c['account'],'status':'PASS','samples':len(rows),'timeouts':sum(t['timed_out'] for t in traces),'zero_call_samples':sum(not r['tool_calls'] for r in rows),'gpu_hours_actual':hours,'quota_remaining_after':remaining,'package_sha256':pins['package_sha256'],'predictions_sha256':digest(out/'predictions.jsonl'),'traces_sha256':digest(out/'predictions.traces.jsonl'),'evidence':str(path),'at':now(),'promote_best':False}
atomic_json(path/'validated-run.json',result)
p=Path('research/lifemate/experiments-submission.jsonl')
assert not any(json.loads(line)['id']==job for line in p.read_text().splitlines())
with p.open('a') as f:f.write(json.dumps(result,ensure_ascii=False)+'\n')
update(job,status='done',completed_at=now(),gpu_hours_actual=hours,quota_remaining_after=remaining,note='Terminal outputs PASS: exact selection/source/model/runtime/actual calls; private public inference, no BEST promotion.')
print(json.dumps(result,ensure_ascii=False))
