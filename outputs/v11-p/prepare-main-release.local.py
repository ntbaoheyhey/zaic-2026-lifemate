import hashlib,json,math,shutil,subprocess,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from autopilot_state import atomic_write,now
from count_model_tensors import read_headers
from submission_entrypoint import verify_package

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def raw_json(value):return (json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
assert shutil.disk_usage('.').free/2**30>=120
out=Path('outputs/release/pipeline-02');assert not out.exists()
measured=Path('outputs/v10-d/v2-results/package.json');meta=json.loads(measured.read_text())
job=json.loads(Path('outputs/kaggle/v9-p-main-pair-a152-03/run.json').read_text())
run=json.loads(Path('outputs/v10-d/v2-results/paired-main/audio152-main-e5.run.json').read_text())
assert run['status']=='complete' and run['source_sha256']==meta['files_sha256']
assert run['config']['package_sha256']==sha(measured)
assert run['config']['controller']==meta['config']
assert meta['config']['timeout']==30
base=Path('outputs/kaggle/v7-c-asr2-a152-01/payload/package')
roles={'llm':Path('models/v10-d-main-download/merged-llm-fp16'),'asr':Path('models/v7-b-asr2-fp16-01')}
resolved={};generated={}
for name,expected in meta['files_sha256'].items():
    candidates=[base/name,Path(name)]
    parts=Path(name).parts
    if len(parts)==3 and parts[0]=='models':candidates.insert(0,roles[parts[1]]/parts[2])
    source=next((p for p in candidates if p.is_file() and sha(p)==expected),None)
    if source is not None:resolved[name]=source;continue
    if name=='configs/control-runtime.json':raw=raw_json(job['runtime_reference'])
    elif len(parts)==3 and parts[0]=='models' and parts[2]=='download-manifest.json':raw=raw_json(run['models'][parts[1]]['manifest'])
    else:
        result=subprocess.run(['git','show',job['source_commit']+':'+name],capture_output=True)
        assert result.returncode==0,'Missing sealed file '+name
        raw=result.stdout
    assert hashlib.sha256(raw).hexdigest()==expected,'Cannot reproduce '+name
    generated[name]=raw
out.mkdir(parents=True)
for name,source in resolved.items():
    target=out/'package'/name;target.parent.mkdir(parents=True,exist_ok=True)
    if source.stat().st_size>500*1024**2:subprocess.run(['cp','-c',str(source),str(target)],check=True)
    else:shutil.copy2(source,target)
for name,raw in generated.items():
    target=out/'package'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
shutil.copy2(measured,out/'package/package.json');verify_package(out/'package')
old=json.loads(Path('outputs/release/pipeline-01/release.json').read_text())
shutil.copy2('scripts/cuda_release_entrypoint.py',out/'cuda_release_entrypoint.py')
release={**old,'id':'pipeline-02','name':'pipeline-02 main E5 ASR2','best_id':'C1+L3+E5+L5+ASR2+MAIN200','measured_best_id':meta['best_id'],'best_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'source_commit':job['source_commit'],'source_snapshot':'outputs/v10-d/v2-results/package.json','package_sha256':sha(measured),'entrypoint_sha256':sha(out/'cuda_release_entrypoint.py'),'quality_score':27.404970760233912,'quality_delta_vs_pipeline01':4.674707602339181,'timeouts_dev_a':3,'quality_retained':True,'gate_passed':False,'final_candidate':False,'gpu_smoke_passed':False,'structural_smoke_passed':False,'status':'prepared-not-validated','dtype_note':'Frozen auto precision observed FP16 on T4; may select BF16 on A30. A30 not measured; no extrapolation.','created_at':now()}
release['backend']={**old['backend'],'gate_run_fingerprint':run.get('fingerprint')}
release['runtime']={**run['config']['device'],'packages':{**run['config']['device']['packages'],'huggingface-hub':'1.10.1','flash-linear-attention':'0.6.0','fla-core':'0.6.0'}}
atomic_write(out/'release.json',release)
docker=Path('outputs/release/pipeline-01/Dockerfile').read_text().replace('pipeline-01 — chưa qua cổng timeout','pipeline-02 main E5 ASR2')
(out/'Dockerfile').write_text(docker)
(out/'.dockerignore').write_text('**/__pycache__\n**/*.pyc\n*.tar*\nverification/\n*.log\n')
audit={}
for role in roles:
    h,files=read_headers(out/'package/models'/role);audit[role]={'elements':sum(math.prod(s['shape']) for s in h.values()),'files':files,'weight_sha256':sha(out/'package/models'/role/'model.safetensors')}
audit['total']=audit['llm']['elements']+audit['asr']['elements'];assert audit['llm']['elements']<5e9 and audit['total']<6e9
atomic_write(out/'tensor-audit.json',audit)
atomic_write(out/'preparation.json',{'time':now(),'sealed_package_sha256':sha(measured),'all_measured_file_hashes_match':True,'files':len(meta['files_sha256']),'tensor_budget_pass':True,'models_copied_with_apfs_clone':True,'no_model_inference_on_mac':True})
print(json.dumps({'out':str(out),'files':len(meta['files_sha256']),'package_sha256':sha(measured),'tensor_total':audit['total']}))
