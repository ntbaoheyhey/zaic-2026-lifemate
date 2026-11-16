from pathlib import Path
from kaggle_common import authenticate,load,sha,metadata,launch,BUS,atomic_json,locked,now
JOB='v23b-wpl-oom-parity-03'
pre=load(Path('kaggle/jobs')/JOB/'cpu-preflight.json')
assert pre['notebook_sha256']==sha(Path('kaggle/jobs')/JOB/'kernel/notebook.ipynb')
assert pre['fixed_asr_source_sha256']==sha('scripts/v22_release_asr.py')
api,owner=authenticate('acc20')
meta=load('kaggle/jobs/v23b-c1178-wpl-all-public-01/kernel/kernel-metadata.json')
with api.build_kaggle_client() as client:
    for kind,refs in [('datasets',meta['dataset_sources']),('kernels',meta['kernel_sources'])]:
        for ref in refs:
            assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
actual=launch('acc20',JOB,api,owner,gpu=True,attempt=3,kernels=meta['kernel_sources'],datasets=meta['dataset_sources'],seconds=3600,note='User09:30 OOM repair:195 retained inputs,3failed+192success;restore192sample suffix allocation history;baseline originalGPU1,fixedGPU0;unchanged C1178alpha1/WPLall;clear prior allocations beforeASR;split only OOM batches;free ASR weights beforeLLM;<=2physicalGPUh;inference only;0fixederrors+192byteexact required;no portal slot.')
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json');d['oom_fixed'].update(status='GPU_VALIDATION_RUNNING',job=JOB,kernel_slug=actual,account='acc20',time=now().isoformat(),criterion=pre['criterion'],code_sha256=pre['fixed_asr_source_sha256'],cpu_tests=17,ruff='PASS');d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=[('OOM pilot RUNNING acc20 '+JOB+':195inputs;original3errors+192parity;<=2GPUh;baselineGPU1;0fixederrors/192exact.' if x.startswith('OOM pilot INTENT') else x) for x in lines];lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
