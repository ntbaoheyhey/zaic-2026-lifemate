from pathlib import Path
source=Path('work/v22/upload-wave1-inputs.py').read_text();prefix=source.split("\nshared = Path(prepared['shared_assets'])\n",1);assert len(prefix)==2
exec(compile(prefix[0],'existing-private-uploader','exec'))
record=prepared['arms']['F4-lr-half'];job=Path('kaggle/jobs')/record['job'];assert sha(job/'plan.local.json')==record['control_sha256']
control=upload('wave1-f4-lr-half-control',[job/'input/v22-plan.zlib',job/'input/v22-worker.py'])
record['dataset_sources']=record['dataset_sources'][:-1]+[control];record['status']='PRIVATE_INPUTS_UPLOADED'
path=bus/'A7-inputs.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(prepared,indent=2)+'\n');tmp.replace(path)
print(json.dumps({'arm':'F4-lr-half','status':'PRIVATE_INPUTS_UPLOADED','gpu_jobs_launched':0}))
