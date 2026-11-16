"""Run the finishing low-LR comparison using only existing private data mounts."""
import argparse,json
from pathlib import Path
from kaggle_common import BUS,authenticate,atomic_json,launch,load,locked,metadata,now,sha

p=argparse.ArgumentParser();p.add_argument('--job',default='v24b-f5-wpl-low-lr-public-01');p.add_argument('--account',choices=['acc18','acc19','acc20'],default='acc19');a=p.parse_args()
job=Path('kaggle/jobs')/a.job;pre=load(job/'cpu-preflight.json')
assert pre['status']=='CPU_PREPARED' and pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
assert pre['candidate_sha256']==sha(pre['asr_candidate']) and pre['conservative_total']<6_000_000_000
candidate=load(pre['asr_candidate']);assert candidate['epoch']==6 and candidate['name']=='W-PL'
assert candidate['public_audio_used_for_training'] is False and candidate['public20_sanity']
deadline=now().fromisoformat('2026-11-15T12:00:00+07:00')
assert (deadline-now()).total_seconds()>=14400,'Do not start a run whose cap crosses the ASR hard stop'
if a.account=='acc18':assert now().isoformat()>='2026-11-14T21:40:00+07:00'
baseline=Path('kaggle/jobs')/pre['baseline_public_job'];oldpre=load(baseline/'cpu-preflight.json')
old_candidate=load(oldpre['asr_candidate']);meta=load(baseline/'kernel/kernel-metadata.json')
datasets=[d for d in meta['dataset_sources'] if d!=old_candidate['dataset_slug']]
assert pre['baseline_input_dataset'] in datasets
kernels=list(dict.fromkeys(meta['kernel_sources']+[candidate['kernel_slug']]))
api,owner=authenticate(a.account)
with api.build_kaggle_client() as client:
 for kind,refs in [('datasets',datasets),('kernels',kernels)]:
  for ref in refs:assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
with locked(BUS/'B-NOW.md'):
 path=BUS/'B-NOW.md';lines=path.read_text().splitlines()
 lines[5]='lowLR public INTENT '+a.job+' '+a.account+':same F5;WPL all5036e6;634/50s;no new data upload;cap4h.'
 lines[-1]='Updated: '+now().isoformat();path.write_text('\n'.join(lines)+'\n')
slug=launch(a.account,a.job,api,owner,gpu=True,kernels=kernels,datasets=datasets,seconds=14400,note='v24-B B10 finishing lowLR experiment:passed pilot/fixed e6 export;F5-c1646alpha1 unchanged;WPL lowLR ASR only;634public/50s;two one-GPU processes;4h wall cap;existing private input mounts only;slot if<=50empty;user uploads.')
with locked(BUS/'B2A.json'):
 path=BUS/'B2A.json';d=load(path);d['wpl_low_lr_public']={**pre,'status':'RUNNING','account':a.account,'kernel_slug':slug,'time':now().isoformat(),'asr_final_changed':False};d['updated']=now().isoformat();atomic_json(path,d)
with locked(BUS/'B-NOW.md'):
 path=BUS/'B-NOW.md';path.write_text(path.read_text().replace('lowLR public INTENT','lowLR public RUNNING'))
print(json.dumps({'job':a.job,'status':'RUNNING','new_data_upload':False}))
