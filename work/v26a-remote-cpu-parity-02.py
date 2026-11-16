"""Seal and run the existing numerical parity test on a private CPU notebook."""
import ast,base64,hashlib,json,sys
from datetime import datetime,timedelta
from pathlib import Path
ROOT=Path('/Users/bao/Documents/ChatGPT/zaic')
SRC=ROOT/'.worktrees/train'
JOB='v26a-offload-cpu-parity-02'
LAUNCH=ROOT/'outputs/kaggle'/JOB/'launch'
LAUNCH.mkdir(parents=True,exist_ok=False)
NAMES=['scripts/v22_training.py','scripts/v20_g0_cuda.py','tests/test_v26a_cpu_offload.py']
FILES={n:(SRC/n).read_text() for n in NAMES}
PINS={n:hashlib.sha256(v.encode()).hexdigest() for n,v in FILES.items()}
for value in FILES.values(): ast.parse(value)
body = r"""
import ast,base64,copy,hashlib,io,json,os,subprocess,sys,time,traceback,types,unittest
from contextlib import nullcontext
from pathlib import Path
from importlib.metadata import version
started=time.monotonic()
receipt={'status':'STARTING','source_sha256':PINS,'synthetic_random_model_only':True,'user_weights_or_task_data_used':False,'gpu_requested':False,'cuda_memory_reduction_verified':False}
root=Path('/kaggle/temp/v26a-offload-cpu-parity');root.mkdir(parents=True,exist_ok=True)
out=Path('/kaggle/working')
try:
    with (out/'parity-install.log').open('w') as log:
        subprocess.run([sys.executable,'-m','pip','uninstall','-y','torchao'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
        subprocess.run([sys.executable,'-m','pip','install','--quiet','transformers==5.13.0','peft==0.21.2','huggingface-hub==1.10.1','tokenizers==0.22.2'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=420)
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['TRANSFORMERS_OFFLINE']='1'
    import torch
    if torch.cuda.is_available(): raise RuntimeError('CPU-only proof must not use a GPU session')
    receipt['versions']={n:version(n) for n in ['torch','transformers','peft','huggingface-hub','tokenizers']}
    for name,text in FILES.items():
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=PINS[name]: raise RuntimeError('source pin changed')
    training=types.ModuleType('v22_training');training.__file__=str(root/'scripts/v22_training.py')
    tree=ast.parse(FILES['scripts/v22_training.py'])
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='training_saved_tensors']
    training.__dict__['nullcontext']=nullcontext
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'actual-training-helper','exec'),training.__dict__)
    sys.modules['v22_training']=training
    helpers=types.ModuleType('v20_g0_cuda')
    tree=ast.parse(FILES['scripts/v20_g0_cuda.py'])
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ['loss_positions','assistant_logits']]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'actual-logits-helper','exec'),helpers.__dict__)
    sys.modules['v20_g0_cuda']=helpers
    scope={'ast':ast,'copy':copy,'Path':Path,'unittest':unittest,'torch':torch,'v22_training':training,'training_saved_tensors':training.training_saved_tensors}
    tree=ast.parse(FILES['tests/test_v26a_cpu_offload.py'])
    nodes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='OffloadArithmeticTests']
    if len(nodes)!=1: raise RuntimeError('exact existing arithmetic test missing')
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'unmodified-arithmetic-test-class','exec'),scope)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(scope['OffloadArithmeticTests'])
    with (out/'parity-test.log').open('w') as stream:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    passed=result.wasSuccessful() and result.testsRun==1 and not result.skipped
    receipt.update(status='PASS' if passed else 'FAIL',tests=result.testsRun,skipped=len(result.skipped),failures=len(result.failures),errors=len(result.errors),log_sha256=hashlib.sha256((out/'parity-test.log').read_bytes()).hexdigest())
except BaseException:
    receipt.update(status='ERROR',traceback=traceback.format_exc())
finally:
    receipt['elapsed_seconds']=time.monotonic()-started
    (out/'parity-result.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)
if receipt['status']!='PASS': raise RuntimeError('Numerical parity was not confirmed')
"""
code='FILES='+repr(FILES)+'\nPINS='+repr(PINS)+'\n'+body
compile(code,'parity-notebook','exec')
nb={'cells':[{'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':code}],'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},'nbformat':4,'nbformat_minor':5}
(LAUNCH/'notebook.ipynb').write_text(json.dumps(nb))
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts'),str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1'),str(ROOT/'outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from kaggle_claims import edit_claims,live_admission
from v26a_kaggle import share
from share_records import metadata,principals
from lifemate.run_io import atomic_json
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
api=authenticate(ROOT,'acc10')
with api.build_kaggle_client() as client:
    req=IntrospectTokenRequest();req.token=client.api_token
    identity=client.security.oauth_client.introspect_token(req)
    if not identity.active: raise RuntimeError('inactive account')
    owner=identity.username
ref=owner+'/zaic26-'+JOB
kernel={'id':ref,'title':'ZAIC26 '+JOB,'code_file':'notebook.ipynb','language':'python','kernel_type':'notebook','is_private':True,'enable_gpu':False,'enable_tpu':False,'enable_internet':True,'dataset_sources':[],'kernel_sources':[],'competition_sources':[]}
atomic_json(LAUNCH/'kernel-metadata.json',kernel)
atomic_json(LAUNCH/'cpu-preflight.json',{'passed':True,'source_sha256':PINS,'notebook_sha256':hashlib.sha256((LAUNCH/'notebook.ipynb').read_bytes()).hexdigest(),'CPU_only':True,'data_or_weights_attached':False,'wall_cap_seconds':900,'gpu_hours_estimate':0,'gate':'Existing exact arithmetic parity before any repaired G1 GPU push'})
with edit_claims(ROOT/'outputs/handoff/kaggle-claims.json',timeout=30,handoff=str(ROOT/'outputs/handoff/v22/A-NOW.md')) as document:
    if any(c.get('job')==JOB for c in document['claims']): raise RuntimeError('Existing claim; do not push again')
    stamp=datetime.now().astimezone()
    observation=live_admission(api,metadata,document,'V26A','acc10',0,next_deadline=(stamp+timedelta(minutes=30)).isoformat(),new_kernel=ref,concurrency_path=ROOT/'outputs/handoff/kaggle-concurrency.json')
    if not observation['inventory_idle']: raise RuntimeError('CPU proof requires an otherwise idle owned account')
    claim={'job':JOB,'session':'V26A','account':'acc10','kernel_slug':ref,'status':'claimed','claimed_at':stamp.isoformat(),'expected_end':(stamp+timedelta(minutes=15)).isoformat(),'gpu_hours_estimate':0,'cpu_wall_seconds':900,'resource':'CPU','quota_at_claim':observation['gpu_hours_remaining'],'authorization':'USER-APPROVED v26-A A3 diagnostic','attempt':1}
    document['claims'].append(claim)
    atomic_json(LAUNCH/'inventory.json',observation);atomic_json(LAUNCH/'claim.json',claim)
atomic_json(LAUNCH/'push-attempt.json',{'time':stamp.isoformat()})
result=api.kernels_push(str(LAUNCH),timeout='900').to_dict()
atomic_json(LAUNCH/'push-result.json',result)
if result.get('versionNumber')!=1 or any(result.get(k) for k in ['error','invalidDatasetSources','invalidKernelSources']): raise RuntimeError('Unexpected push response; reconcile before any repeat')
if result['ref'].removeprefix('/code/')!=ref: raise RuntimeError('Unexpected pushed identity')
with edit_claims(ROOT/'outputs/handoff/kaggle-claims.json',timeout=30,handoff=str(ROOT/'outputs/handoff/v22/A-NOW.md')) as document:
    c=next(c for c in document['claims'] if c['job']==JOB)
    c.update(status='running',notebook_version=1,submitted_at=datetime.now().astimezone().isoformat())
share(api,metadata,principals,'kernels',ref,owner,LAUNCH/'sharing-kernel.json')
with api.build_kaggle_client() as client: detail=metadata(client,{'kind':'kernels','ref':ref})
if not detail['isPrivate'] or detail['enableGpu'] or detail['datasetDataSources'] or detail['kernelDataSources']: raise RuntimeError('CPU-only privacy or attachment mismatch')
atomic_json(LAUNCH/'privacy.json',{'private':True,'group_editor_verified':True,'CPU_only_verified':True,'attachments_empty_verified':True})
print(json.dumps({'job':JOB,'submitted':True,'CPU_only':True,'cap_seconds':900}),flush=True)
