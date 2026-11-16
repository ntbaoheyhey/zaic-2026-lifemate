"""Collect only C's requested dev transcripts, metrics and bounded-run evidence."""
import json
import sys
from pathlib import Path
from kaggle_common import authenticate, load, sha, now, BUS, locked, edit_claims, atomic_json
from v22_results import append_results

JOB = 'v23b-c5-context534-01'
REQUEST = 'C5-context-bias534-v1'
matches = [c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==JOB]
if not matches:
    print('C1B_NOT_LAUNCHED'); sys.exit(0)
claim = matches[0]
assert claim['session']=='V23B' and claim['account'] in {'acc18','acc19','acc20'}
pre = load(Path('kaggle/jobs')/JOB/'cpu-preflight.json')
destination = Path('outputs/kaggle')/JOB/'collected'
saved = destination/'collection.json'
if not saved.exists():
    api, _ = authenticate(claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c = next(c for c in document['claims'] if c['job']==JOB)
        c.update(last_verified_at=now().isoformat(), last_remote_status=status)
    if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job':JOB,'status':status})); sys.exit(0)
    privacy = load(destination.parent/'launch/privacy.json')
    assert privacy['private'] and privacy['group_editor_verified']
    destination.mkdir(parents=True, exist_ok=True)
    pattern = r'^(c5-context-gpu-01/(metrics[.]json|[a-z0-9_]+-transcripts[.]jsonl)|input-provenance[.]json|install[.]log|probe[.]log|wall-result[.]json)$'
    cursor, seen = None, set()
    while True:
        files, cursor = api.kernels_output(claim['kernel_slug']+'/1',str(destination),file_pattern=pattern,quiet=True,force=False,page_size=100,page_token=cursor)
        if not cursor:
            break
        assert cursor not in seen; seen.add(cursor)
    quota = api.quota_view().gpu_quota
    assert quota.time_reserved.total_seconds()==0
    remaining = (quota.total_time_allowed-quota.time_used).total_seconds()/3600
    actual = claim['quota_at_claim']-remaining
    assert actual >= 0
    receipt = {'job':JOB,'time':now().isoformat(),'remote_status':status,'gpu_hours_actual':actual,
        'quota_remaining_after':remaining,'model_weights_downloaded':False,
        'files_sha256':{str(p.relative_to(destination)):sha(p) for p in destination.rglob('*') if p.is_file() and p.name!='collection.json'}}
    atomic_json(saved,receipt)
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c = next(c for c in document['claims'] if c['job']==JOB)
        c.update(status='done',collected_at=receipt['time'],gpu_hours_actual=actual,quota_remaining_after=remaining)
receipt = load(saved)
if receipt['remote_status']!='COMPLETE':
    with locked(BUS/'B2C.json'):
        d=load(BUS/'B2C.json'); d['updated']=now().isoformat()
        d['requests'][REQUEST].update(status='FAILED_DIAGNOSE',remote_status=receipt['remote_status'],collection=str(saved))
        atomic_json(BUS/'B2C.json',d)
    print(json.dumps({'job':JOB,'status':'FAILED_DIAGNOSE','evidence':str(destination)})); sys.exit(1)
provenance = load(destination/'input-provenance.json')
assert provenance['source_sha256']==pre['source_sha256']
assert provenance['clips_sha256']==pre['clips_sha256'] and provenance['model_sha256']==pre['model_sha256']
assert provenance['leak_check']=='pass' and provenance['gold_loaded'] is False
metrics = load(destination/'c5-context-gpu-01/metrics.json')
assert metrics['gold_labels_loaded'] is False and all(v in metrics for v in pre['variants'])
request = next(r for r in load(BUS/'C2B.json')['gpu_requests'] if r['id']==REQUEST)
expected = {r['clip'] for r in map(json.loads,Path(request['clip_list']).read_text().splitlines())}
assert len(expected)==534 and sha(request['clip_list'])==pre['clips_sha256']
return_paths = [destination/'c5-context-gpu-01/metrics.json']
rows = []
for variant, measurement in ((v,metrics[v]) for v in pre['variants']):
    path = destination/'c5-context-gpu-01'/f'{variant}-transcripts.jsonl'
    records = [json.loads(s) for s in path.read_text().splitlines()]
    assert len(records)==534 and {r['clip'] for r in records}==expected
    assert sha(path)==measurement['sha256'] and measurement['clips']==534
    assert sum(not r['text'] for r in records)==measurement['empty']
    return_paths.append(path)
    rows.append({'session':'B','time':receipt['time'],'model':'W-PM','checkpoint':'W-PM-epoch4',
        'recipe':'C5 paired context bias '+variant+';ASR_DEV inference only','epoch':4,
        'metric':'C5_ASR_DEV_empty_'+variant,'value':measurement['empty'],'clips':534,'job':JOB,
        'transcripts_sha256':sha(path),'T4_seconds_per_sample':measurement['decode_seconds']/152,
        'a30_asr_seconds_p95_estimate':measurement['sample_seconds_p95']/2.5})
output = Path(request['output']); output.mkdir(parents=True,exist_ok=True)
for source in return_paths:
    target = output/source.name
    if target.exists():
        assert sha(target)==sha(source), 'Do not replace a C artifact'
    else:
        target.write_bytes(source.read_bytes())
record = {'status':'READY','job':JOB,'time':receipt['time'],'path':str(output),'clips':534,
    'variants':pre['variants'],'leak_check':'pass','optimization_steps':0,
    'source_commit':pre['source_commit'],'model_sha256':pre['model_sha256'],
    'metrics_sha256':sha(output/'metrics.json'),'files_sha256':{p.name:sha(p) for p in return_paths},
    'collection':str(saved),'scoring':'C scores locally with its fixed rules; shipping ASR unchanged'}
atomic_json(BUS/'c5-context534-B-receipt.json',record)
append_results(BUS/'RESULTS.jsonl',rows)
with locked(BUS/'B2C.json'):
    d=load(BUS/'B2C.json'); d['updated']=now().isoformat(); d['requests'][REQUEST]=record
    atomic_json(BUS/'B2C.json',d)
print(json.dumps({'status':'READY','request':REQUEST,'path':str(output),'clips':534,'variants':2}))
