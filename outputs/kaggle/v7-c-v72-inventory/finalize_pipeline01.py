import datetime,hashlib,json,os,pathlib,sys
R=pathlib.Path('/Users/bao/Documents/ChatGPT/zaic');W=R/'.worktrees/deploy'
job='v73-c-pipeline01-s5-01';folder=R/'outputs/kaggle'/job;out=folder/'results';release=R/'outputs/release/pipeline-01'
request_path=R/'outputs/handoff/pipeline-requests.json';request=json.loads(request_path.read_text())
assert request['id']=='pipeline-01' and request['status']=='in_progress'
record=json.loads((folder/'run.json').read_text());assert record['status']=='COMPLETE'
verification=json.loads((out/'verification.json').read_text());summary=json.loads((out/'submission.summary.json').read_text());run=json.loads((out/'submission.run.json').read_text());spec=json.loads((release/'release.json').read_text())
assert verification['format']=='PASS' and verification['samples']==5 and verification['execution_errors']==0
assert verification['package_sha256']==request['package_sha256']==run['config']['package_sha256']
assert verification['entrypoint_sha256']==spec['entrypoint_sha256']==hashlib.sha256((release/'cuda_release_entrypoint.py').read_bytes()).hexdigest()
assert run['source_sha256']==request['source_sha256'] and run['status']=='complete'
expected=dict(line.split('==') for line in (release/'runtime-requirements.txt').read_text().splitlines() if line)
assert verification['runtime_versions']==expected
for k in ['python_version','torch_version','cuda_version','dtype']:
 assert summary[k]==request['runtime'][k]
assert summary['gpu_name']=='Tesla T4' and summary['samples']==5 and summary['execution_errors']==0 and summary['uncertain_tool_calls']==0
rows=[json.loads(s) for s in (out/'submission.jsonl').read_text().splitlines()]
traces=[json.loads(s) for s in (out/'submission.traces.jsonl').read_text().splitlines()]
ids=json.loads((folder/'payload/dev-a-input/dev-a.json').read_text())['partitions']['dev-A'][:5]
assert [r['id'] for r in rows]==ids and [r['id'] for r in traces]==ids
sys.path[:0]=[str(release/'package/scripts'),str(release/'package/src')]
from submission_entrypoint import validate_predictions
validation=validate_predictions(rows,traces,ids);assert validation['unknown_state_hashes']==0
assert all(set(r)=={'id','tool_calls','state_hash'} for r in rows)
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).isoformat(timespec='seconds')
qa=json.loads((release/'verification.json').read_text());qa.update(status='verified-user-exception',completed_at=now,gate_passed=False,kaggle_smoke={**verification,'job':job,'status':'PASS','same_pip_packages':len(expected),'local_validation':validation})
(release/'verification.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2)+'\n')
archive=json.loads((release/'archive.json').read_text());assert (release/archive['path']).stat().st_size==archive['bytes']
checks=[archive['sha256']+'  '+archive['path']]
for rel in ['README.md','release.json','image.json','archive.json','verification.json','runtime-requirements.txt','cuda_release_entrypoint.py','Dockerfile','docs/submission-format.md','package/package.json']:
 checks.append(hashlib.sha256((release/rel).read_bytes()).hexdigest()+'  '+rel)
(release/'SHA256SUMS').write_text('\n'.join(checks)+'\n')
def atomic(p,d):
 t=p.with_name(p.name+'.C.tmp');t.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n');os.replace(t,p)
summary_out={'id':job,'kind':'pipeline-docker-entrypoint-smoke','platform':'kaggle','gpu':'Tesla T4','dtype':'float16','partition':'dev-A','samples':5,'timeouts':summary['timeouts'],'execution_errors':0,'p50_seconds':summary['p50_seconds'],'p95_seconds':summary['p95_seconds'],'format':'PASS','decision':'release-pipeline-01-by-user-exception','quality_gate_passed':False,'official_score_claim':False,'entrypoint_sha256':verification['entrypoint_sha256'],'package_sha256':request['package_sha256'],'same_pip_packages':len(expected),'completed_at':now,'results':'outputs/kaggle/'+job+'/results','release':'outputs/release/pipeline-01','archive_sha256':archive['sha256'],'image_id':qa['image']['image_id']}
sp=W/'research/lifemate'/('v73-c-pipeline01-s5-01-summary.json');assert not sp.exists();sp.write_text(json.dumps(summary_out,ensure_ascii=False,indent=2)+'\n')
journal=W/'research/lifemate/experiments-deploy.jsonl';past=[json.loads(s) for s in journal.read_text().splitlines() if s];assert not any(x['id']==job for x in past)
with journal.open('a') as f:f.write(json.dumps({**summary_out,'summary':'research/lifemate/'+sp.name},ensure_ascii=False)+'\n')
request=json.loads(request_path.read_text());assert request['id']=='pipeline-01' and request['status']=='in_progress'
request.update(status='done',completed_at=now,updated_at=now,release_path='outputs/release/pipeline-01',release_name=spec['name'],archive_path='outputs/release/pipeline-01/'+archive['path'],sha256=archive['sha256'],archive_bytes=archive['bytes'],readme='outputs/release/pipeline-01/README.md',sha256_manifest='outputs/release/pipeline-01/SHA256SUMS',verification='outputs/release/pipeline-01/verification.json',cpu_structural_smoke_passed=True,kaggle_smoke_status='PASS',kaggle_smoke_timeouts=summary['timeouts'],gate_passed=False)
atomic(request_path,request)
p=R/'outputs/deploy-state.json';d=json.loads(p.read_text());d['pipeline_01'].update(status='done',completed_at=now,gate_passed=False,release='outputs/release/pipeline-01',summary='research/lifemate/'+sp.name)
j=next(j for j in d['kaggle_jobs'] if j['id']==job);j.update(status='COMPLETE',journaled=True,summary='research/lifemate/'+sp.name,format='PASS',timeouts=summary['timeouts'])
d['docker'].update(status='pipeline-01-complete-user-exception',pipeline_01_release='outputs/release/pipeline-01')
d.update(updated_at=now,last_update=now);atomic(p,d)
print(json.dumps({k:summary_out[k] for k in ['samples','timeouts','format','same_pip_packages','release','archive_sha256']}))
