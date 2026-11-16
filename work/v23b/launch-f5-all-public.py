"""Launch B4's F5 comparison after verified model export and memory repair."""
import json,time
from pathlib import Path
from kaggle_common import BUS,authenticate,load,sha,atomic_json,locked,now,share,metadata,launch
JOB='v23b-f5-c1646-wpm-all-public-01';job=Path('kaggle/jobs')/JOB
pre=load(job/'cpu-preflight.json');assert pre['passed'] and pre['notebook_sha256']==sha(job/'kernel/notebook.ipynb')
b=load(BUS/'B2A.json');assert b['oom_fixed']['status']=='GPU_VALIDATED' and b['oom_fixed']['code_sha256']==sha('scripts/v22_release_asr.py')
record=load(pre['asr_candidate']);assert record['public_run_gate_pass'] and record['name']=='W-PM'
api,owner=authenticate('acc20');dataset=owner+'/'+JOB+'-input';out=Path('outputs/kaggle')/JOB/'launch';out.mkdir(parents=True,exist_ok=True)
atomic_json(job/'input/dataset-metadata.json',{'id':dataset,'title':'ZAIC26 F5 all-clips WPM public inputs','licenses':[{'name':'other'}]})
if not (out/'dataset-create.json').exists():
    assert not (out/'dataset-attempt.json').exists(),'Reconcile prior creation'
    atomic_json(out/'dataset-attempt.json',{'time':now().isoformat()})
    created=api.dataset_create_new(str(job/'input'),public=False,quiet=True,convert_to_csv=False).to_dict()
    atomic_json(out/'dataset-create.json',created);assert not created.get('error')
for _ in range(30):
    try:
        ready=json.loads(api.dataset_status(dataset,format='json'))['status']=='ready'
    except Exception as error:
        if getattr(getattr(error,'response',None),'status_code',None)!=403:raise
        ready=False
    if ready:break
    time.sleep(2)
else:raise RuntimeError('Private input still processing; resume without recreating')
share(api,owner,'datasets',dataset,out/'input-privacy.json')
datasets=[dataset,record['dataset_slug']];kernels=[]
for i in (0,1):
    parent=Path('outputs/kaggle')/f'v23a-f5-seg1-c00001646-first-742ac441-p{i}-01'/'launch'
    meta=load(parent/'kernel/kernel-metadata.json')
    datasets+=meta['dataset_sources'];kernels+=meta['kernel_sources']
datasets=list(dict.fromkeys(datasets));kernels=list(dict.fromkeys(kernels))
# Remove the old ASR dataset; retain A's exact public-input datasets and LLM output.
old_asr=b['asr_final']['dataset_slug']
datasets=[d for d in datasets if d!=old_asr]
with api.build_kaggle_client() as client:
    for kind,refs in [('datasets',datasets),('kernels',kernels)]:
        for ref in refs:assert metadata(client,{'kind':kind,'ref':ref})['isPrivate']
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=[('B4 public INTENT acc20 '+JOB+':same F5-c1646 alpha1;all5036 WPM e6;validated memoryfix;634samples/50s.' if x.startswith('B4') else x) for x in lines];lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
actual=launch('acc20',JOB,api,owner,gpu=True,kernels=kernels,datasets=datasets,seconds=14400,note='User09:30 B4:BEST F5-c1646alpha1 + WPM all5036e6;two317shards oneGPU/process;50s measurement;verifiedgeneric ASR memoryfix;conservative5.175B;no labels/testtraining;user ranks portal slot;private/group.')
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json');d['asr_all_public']={'status':'RUNNING','job':JOB,'kernel_slug':actual,'account':'acc20','time':now().isoformat(),'llm':'F5-c1646 alpha1','asr':'W-PM all5036 epoch6','samples':634,'watchdog':50,'candidate':pre['asr_candidate'],'memory_fix_commit':pre['memory_fix_commit'],'public_score':None,'request_to_A':'B4 uses the current BEST LLM as requested; rank this file with F5+WPLall once ready. No extra portal slot requested.'};d['updated']=now().isoformat();atomic_json(BUS/'B2A.json',d)
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines();lines=[x.replace('B4 public INTENT','B4 public RUNNING') for x in lines];lines[-1]='Updated: '+now().isoformat();p.write_text('\n'.join(lines)+'\n')
