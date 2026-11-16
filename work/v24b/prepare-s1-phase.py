"""Operational S1 phase preparation; all real packaging is time-gated to18:00."""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import zlib
from pathlib import Path

from kaggle_common import BUS, atomic_json, authenticate, launch, load, locked, metadata, now, sha
from v24_release_prepare import notebook, overlay, prepare
from v21_release import visible_rows

p=argparse.ArgumentParser()
p.add_argument('--mode',choices=['merge','p50','p30','notebook'],required=True)
p.add_argument('--shard',type=int,choices=[0,1])
p.add_argument('--account',choices=['acc1','acc18','acc19','acc20'],required=True)
p.add_argument('--attempt',type=int,choices=[1,2,3],default=1)
p.add_argument('--launch',action='store_true')
a=p.parse_args()
assert now()>=datetime.datetime.fromisoformat('2026-11-14T18:00:00+07:00'),'S1 packaging starts18:00 VN'
assert now()<datetime.datetime.fromisoformat('2026-11-16T18:00:00+07:00'),'No rebuild after Monday18:00'
assert a.account!='acc18' or now()>=datetime.datetime.fromisoformat('2026-11-14T21:40:00+07:00')
assert (a.mode=='merge')==(a.shard is None)
repo=Path.cwd();base=Path('kaggle/jobs/v23b-f5-c1646-wpm-all-public-01')
container=Path('outputs/release/v24-solution1');context=container/'context'
ready=load('work/v24b/source-readiness.json')
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
if context.exists():
 head=load(context/'release.json')['source_commit']
assert ready['source_commit']==head and ready['full_suite']=='PASS' and ready['ruff']=='PASS'
assert sha(ready['full_suite_log'])==ready['full_suite_log_sha256']
assert sha(ready['ruff_log'])==ready['ruff_log_sha256']
handoff=load(BUS/'A2B.json');contract=handoff['inference_contract'];selected=handoff['solution1_llm']
assert selected['checkpoint']=='F5-c1646' and selected['alpha']==1.0
assert selected['public_score']==52.35 and selected['public_sha256']==contract['public_result']['public_sha256']
main=repo.parents[1]
spec_path=main/contract['spec'];assert sha(spec_path)==contract['spec_sha256']
spec=load(spec_path)
assert spec['adapter_sha256']==selected['adapter_sha256'] and spec['base_sha256']==selected['base_sha256']
assert spec['alpha']==1.0 and spec['inference_transform']=='untied-merge-cache-i10'
free=shutil.disk_usage(repo).free/2**30;assert free>=100,'Preserve80GiB with staging headroom'
suffix='' if a.shard is None else '-p'+str(a.shard)
jobid=f'v24b-s1-{a.mode}{suffix}-{a.attempt:02d}'
job=Path('kaggle/jobs')/jobid
assert not (Path('outputs/kaggle')/jobid/'launch/push-attempt.json').exists()
with locked(BUS/'B-NOW.md'):
 q=BUS/'B-NOW.md';lines=q.read_text().splitlines();lines[3]=f'Current action: S1 {a.mode} INTENT {jobid};frozen source{head[:8]};free{free:.1f}GiB;live quota+claim required.';lines[-1]='Updated: '+now().isoformat();q.write_text('\n'.join(lines)+'\n')
if not context.exists():
 assert a.mode=='merge'
 root=Path(os.environ.get('LIFEMATE_DATA_ROOT',str(Path.home()/'Downloads/train+public_test')))
 rows=visible_rows({'input':root/'public_test/public_test.jsonl','split':'public_test'},root,release_input=True)
 release=prepare(repo,Path('outputs/release/v22-solution1/context'),context,contract,rows)
 shutil.copyfile(context/'release.json',container/'source-release.json')
 with (container/'STATE.md').open('a') as f:f.write('\nSource staged and frozen '+head+' at '+now().isoformat()+'. Full suite/Ruff receipt:work/v24b/source-readiness.json. No GPU parity yet.\n')
 with locked(BUS/'B2C.json'):
  d=load(BUS/'B2C.json');d['frozen_source']={'time':now().isoformat(),'context':str(context),'source_commit':head,'release_sha256':sha(context/'release.json'),'parity_status':'NOT_STARTED','request':'Rerun all mandatory rehearsal cases on this source;use the existing two-callable hook.'};d['updated']=now().isoformat();atomic_json(BUS/'B2C.json',d)
release=load(context/'release.json');assert release['source_commit']==head
assert release['status'] in ['source-only','qualification'],'Do not overwrite a sealed package'
basepre=load(base/'cpu-preflight.json')
packed=base/'input/p0-plan.zlib';assert sha(packed)==basepre['shards'][0]['packed_sha256']
reference=json.loads(zlib.decompress(packed.read_bytes()))
asr=load('work/v24b/existing-wpl-all-candidate.json')
asr={k:asr[k] for k in ['name','kind','repo','revision','licence','release_date','parameters_conservative','files_sha256']}
assert asr['files_sha256']==contract['asr']['files_sha256'] and asr['parameters_conservative']==1543304960
wall=3600 if a.mode=='merge' else 14400
plan={'authorization':'USER-APPROVED v24-B','training':False,'mode':a.mode,'job':jobid,'source_commit':head,'hard_wall_seconds':wall,'physical_gpu_hour_cap':2*wall/3600}
datasets=[load(base/'input/dataset-metadata.json')['id']];kernels=[]
if a.mode=='merge':
 plan.update(spec=spec,model=reference['model'],asr=asr)
 datasets += [selected['dataset_slug'],contract['asr']['dataset_slug']]
else:
 merged_path=container/'merge-collection.json'
 if not merged_path.exists():merged_path=container/'merge-remote-verified.json'
 merged=load(merged_path)
 if release['status']=='source-only':
  from v24_release_collect import merge_contract
  remote=Path(merged['qualified_release'])
  assert sha(remote)==merged['release_sha256']
  assert sha(context/'release.json')==merged['source_release_sha256']
  result_path=Path(merged['merge_result'])
  assert sha(result_path)==merged['merge_result_sha256']
  qualified=load(remote)
  merge_contract(release,qualified,load(result_path),load(result_path.parent/'runtime.json'))
  release=qualified
 else:assert release['status']=='qualification' and sha(context/'release.json')==merged['release_sha256']
 plan.update(qualified_release_sha256=merged['release_sha256'],seconds=50 if a.mode in ['p50','notebook'] else 30,shard=a.shard,
             input_manifests_sha256=[json.loads(zlib.decompress((base/f'input/p{i}-plan.zlib').read_bytes()))['input_manifest_sha256'] for i in (0,1)])
 kernels=[merged['kernel_slug']]
 oldmeta=load(base/'kernel/kernel-metadata.json')
 datasets += [d for d in oldmeta['dataset_sources'] if 'v23a-f5-seg1-c00001646-first-742ac441-p' in d]
 assert len(datasets)==3
payload=overlay(context,packed,basepre['shards'][0]['packed_sha256'])
if a.mode!='merge':
 qualified_path=Path(merged.get('qualified_release',str(Path('outputs/kaggle')/merged['job']/'collected/release/release.json')))
 assert sha(qualified_path)==merged['release_sha256']
 payload['release']=qualified_path.read_text()
(job/'kernel').mkdir(parents=True,exist_ok=True)
atomic_json(job/'kernel/notebook.ipynb',notebook(payload,plan))
atomic_json(job/'cpu-preflight.json',{'status':'PREPARED_FROZEN_SOURCE','time':now().isoformat(),'job':jobid,'source_commit':head,'source_release_sha256':__import__('hashlib').sha256(payload['release'].encode()).hexdigest(),'notebook_sha256':sha(job/'kernel/notebook.ipynb'),'hard_wall_seconds':wall,'physical_gpu_hour_cap':plan['physical_gpu_hour_cap'],'new_data_upload_required':False,'datasets':datasets,'kernels':kernels,'plan':plan})
if not a.launch:
 print(json.dumps({'status':'PREPARED','job':jobid,'notebook_bytes':(job/'kernel/notebook.ipynb').stat().st_size}));raise SystemExit
api,owner=authenticate(a.account)
with api.build_kaggle_client() as client:
 for kind,refs in [('datasets',datasets),('kernels',kernels)]:
  for ref in refs:assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
actual=launch(a.account,jobid,api,owner,gpu=True,kernels=kernels,datasets=datasets,seconds=wall,attempt=a.attempt,
 note=f'v24-B B11 S1 {a.mode};frozen source{head};one GPU/process;inference-only;physical cap{plan["physical_gpu_hour_cap"]}h;no new data upload;all parity reviewed before seal.')
with (container/'STATE.md').open('a') as f:f.write('\nLaunched '+jobid+' at '+now().isoformat()+';mode='+a.mode+';source='+head+'. Poll with work/v24b/monitor.py; collect only after terminal.\n')
