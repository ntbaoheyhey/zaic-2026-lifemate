"""Finalize a private all-clips ASR dataset from an exact scoped-upload receipt."""
import argparse
import json
from pathlib import Path

from kaggle_common import BUS, authenticate, atomic_json, edit_claims, load, locked, now, sha, share
from v22_asr_publish_prepare import dataset_request

parser=argparse.ArgumentParser()
parser.add_argument('--job',choices=['v23b-asr-all-wpm-01','v23b-asr-all-wpm-aug-01']+[f'v23b-wpl-all-export-{i:02d}' for i in (1,2,3)],required=True)
args=parser.parse_args()
record_path=BUS/(args.job+'-inference-candidate.json')
if record_path.exists():
    print('ALL_TRAIN_PRIVATE_DATASET_ALREADY_READY');raise SystemExit(0)
source=load(BUS/(args.job+'-collected.json'))
export_path=Path(source['export_receipt']);export=load(export_path)
jobid=args.job.rsplit('-',1)[0]+'-publish-'+args.job.rsplit('-',1)[1]
claims=[c for c in load('outputs/handoff/kaggle-claims.json')['claims'] if c['job']==jobid]
if not claims:
    print('ALL_TRAIN_PUBLICATION_NOT_LAUNCHED');raise SystemExit(0)
claim=claims[0];assert claim['session']=='V23B' and claim['gpu_enabled'] is False
out=Path('outputs/kaggle')/jobid;dest=out/'collected';saved=dest/'collection.json'
api,owner=authenticate(claim['account'])
if not saved.exists():
    status=str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c=next(c for c in document['claims'] if c['job']==jobid)
        c.update(last_remote_status=status,last_verified_at=now().isoformat())
    if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
        print(json.dumps({'job':jobid,'status':status}));raise SystemExit(0)
    dest.mkdir(parents=True,exist_ok=True)
    _,cursor=api.kernels_output(claim['kernel_slug']+'/1',str(dest),file_pattern=r'^publication[.]json$',quiet=True,force=False,page_size=100)
    assert not cursor
    privacy=load(out/'launch/privacy.json');assert privacy['private'] and privacy['group_editor_verified']
    receipt={'job':jobid,'time':now().isoformat(),'remote_status':status,'gpu_hours_actual':0,
        'weights_downloaded':False,'files_sha256':{p.name:sha(p) for p in dest.glob('*.json') if p.name!='collection.json'}}
    atomic_json(saved,receipt)
    with edit_claims(handoff=str(BUS/'B-NOW.md')) as document:
        c=next(c for c in document['claims'] if c['job']==jobid)
        c.update(status='done',collected_at=receipt['time'],gpu_hours_actual=0)
assert load(saved)['remote_status']=='COMPLETE','Diagnose upload failure before retry'
uploaded=load(dest/'publication.json')
augmented=bool(source['recipe'].get('augmentation_profile'))
slug='zaic26-wpl-all-inference-v23b' if args.job.startswith('v23b-wpl-all-export-') else ('zaic26-wpm-all-aug-inference-v23b' if augmented else 'zaic26-wpm-all-inference-v23b')
request=dataset_request(owner,slug,export_path,out/'upload-slots.private.json',uploaded)
dataset=owner+'/'+slug
if not (out/'dataset-create.json').exists():
    assert not (out/'dataset-create-attempt.json').exists(),'Reconcile dataset creation before any retry'
    atomic_json(out/'dataset-create-attempt.json',{'time':now().isoformat(),'slug':dataset})
    with api.build_kaggle_client() as client:
        response=client.datasets.dataset_api_client.create_dataset(request).to_dict()
    atomic_json(out/'dataset-create.json',response)
    assert not response.get('error')
try:
    status=json.loads(api.dataset_status(dataset,format='json'))['status']
except Exception as exc:
    if getattr(getattr(exc,'response',None),'status_code',None)!=403:raise
    status='processing'
if status!='ready':
    print(json.dumps({'job':jobid,'dataset_status':status}));raise SystemExit(0)
share(api,owner,'datasets',dataset,out/'dataset-privacy.json')
listing=api.dataset_list_files(dataset,page_size=100).to_dict()
assert not listing.get('nextPageToken')
assert {f['name'] for f in listing['datasetFiles']}==set(export['files_sha256'])
atomic_json(out/'dataset-file-list.json',listing)
record={**source,'status':'READY_FOR_PUBLIC','source_type':'private_dataset','dataset_slug':dataset,
    'kaggle_slug':dataset,'dataset_version':1,'model_path':'.','model_subdirectory':'.',
    'publication_job':jobid,'time':now().isoformat(),'public20_sanity':'PASS','public_run_gate_pass':True,
    'sanity_review':str(BUS/(args.job+'-sanity-review.json')),'params':export['parameters_conservative'],
    'next':('F5-c1646 alpha1 public comparison; A ranks portal slots.' if args.job == 'v23b-asr-all-wpm-01' else 'One unchanged C2-c1178 alpha1 public file; adopt only at current public best plus0.30.')}
atomic_json(record_path,record)
with locked(BUS/'B2A.json'):
    data=load(BUS/'B2A.json');data['asr_wpl_all_candidate' if args.job.startswith('v23b-wpl-all-export-') else ('asr_aug_candidate' if augmented else 'asr_all_candidate')]=record
    data['updated']=now().isoformat();atomic_json(BUS/'B2A.json',data)
print(json.dumps({'job':jobid,'status':record['status'],'params':record['params'],
    'sha256':record['sha256'],'private_group_shared':True,'local_weights':False}))
