"""Prepare one registered public plan and parallel speculative export without GPU."""
import ast,base64,copy,hashlib,json,shutil,sys,zlib
from common import ROOT,HERE,B,REGISTRY,job,load,sha,write,public_plan,check_public,sealed_public,AUTH,now
sys.path.append(str(ROOT/'.worktrees/ship/scripts'))
from v24_release_prepare import notebook,overlay,restore
from v20_g1_evaluate import verify_files
BUS=ROOT/'outputs/handoff/v22'
BASE=ROOT/'outputs/release/v27-s3/weights-preparation-r02'
SOURCES=['scripts/v20_g1_evaluate.py','scripts/v208_merge_probe.py','scripts/v20_model_download.py','scripts/v208_g1_eval_worker.py','src/lifemate/backends.py','src/lifemate/cuda_cache.py','scripts/v23_soup.py','scripts/wiseft_audio.py']
def export(key):
 public,pre,files,parents,kernels=check_public(key,raw=False)
 spec=pre['checkpoint_spec'];work=HERE/'exports'/job(key,'merge');context=work/'source'
 assert not work.exists();assert shutil.disk_usage(ROOT).free>=95*2**30
 baseline=load(BASE/'source/release.json');verify_files(BASE/'source',baseline['source_sha256'])
 context.mkdir(parents=True);release=copy.deepcopy(baseline)
 for name in release['source_sha256']:
  target=context/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(BASE/'source'/name,target)
 for name in SOURCES:
  raw=base64.b64decode(public['files'][name],validate=True);assert hashlib.sha256(raw).hexdigest()==public['pins'][name]
  target=context/'package'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);release['source_sha256']['package/'+name]=public['pins'][name]
 name='package/scripts/v281_export_worker.py';shutil.copyfile(HERE/'export_remote.py',context/name);release['source_sha256'][name]=sha(context/name)
 release.update(checkpoint_spec_sha256=public['pins']['spec.json'],reference_public_sha256=None,training_reproduction='Speculative v28.1 inference export; public score and final qualification pending',v281_export={'public_job':job(key),'public_plan_sha256':pre['plan_sha256'],'session':'V27','measured_merge_sources':SOURCES,'final_image':False})
 write(context/'release.json',release)
 plan=load(BASE/'plan.local.json');plan.update(job=job(key,'merge'),policy='v28.1-W4b',spec=spec,session='V27',v27_authorization=AUTH)
 assert plan['model']==public['model'] and plan['asr']['files_sha256']==spec['asr_sha256']
 base=ROOT/'.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01';packed=base/'input/p0-plan.zlib'
 payload=overlay(context,packed,load(base/'cpu-preflight.json')['shards'][0]['packed_sha256']);nb=notebook(payload,plan)
 code=''.join(nb['cells'][0]['source']);needle="root/'package/scripts/v24_release_worker.py'";assert code.count(needle)==1
 code=code.replace(needle,"root/'package/scripts/v281_export_worker.py'");compile(code,'<v281-export>','exec');nb['cells'][0]['source']=code.splitlines(True)
 write(work/'notebook.ipynb',nb);write(work/'plan.local.json',plan)
 assert (work/'notebook.ipynb').stat().st_size<1000000
 assert restore(payload,packed,work/'roundtrip')==release;verify_files(work/'roundtrip',release['source_sha256'])
 record={'time':now().isoformat(),'status':'CPU_PREPARED_AWAIT_SEPARATE_CHECKER','job':job(key,'merge'),'public_job':job(key),'public_sha256':None,'public_score':None,'public_plan_sha256':pre['plan_sha256'],'account':REGISTRY[key]['export_account'],'session':'V27','training':False,'plan_sha256':sha(work/'plan.local.json'),'notebook_sha256':sha(work/'notebook.ipynb'),'source_release_sha256':sha(context/'release.json'),'kernels':kernels,'datasets':load(BASE/'preflight.json')['datasets'],'wall_cap_hours':1,'physical_gpu_hour_cap':2,'weights_downloaded':False,'selection':'W4b parallel export; no public result or promotion asserted'}
 write(work/'preflight.json',record);print(json.dumps({'job':record['job'],'prepared':True}))
def checker(key):
 public,pre,files,parents,kernels=check_public(key,raw=True)
 learn=(ROOT/'research/lifemate/v27-LEARN.md').read_text();assert 'V28.1 validation/export admission14:25' in learn
 tests=load(HERE/'tests-result.json');assert tests['successful'] and tests['skipped']==0 and tests['tests_run']>=4
 for name in ('v23_soup.py','v20_g1_evaluate.py'):assert tests['runtime_sha256'][name]==sha(HERE/'runtime'/name)
 origin=ROOT/'outputs/kaggle'/job(key)/'launch'
 for name in ('kernel/notebook.ipynb','input/public-worker.py'):
  code=''.join(load(origin/name)['cells'][0]['source']) if name.endswith('ipynb') else (origin/name).read_text();compile(code,name,'exec')
 assert pre['controller_freeze']['commit']=='453ae9f1f3cafd4485cefbbfa2f75db458786f77'
 report={'time':now().isoformat(),'verdict':'GO','job':job(key),'plan_sha256':sha(origin/'plan.local.json'),'preflight_sha256':sha(origin/'cpu-preflight.json'),'notebook_sha256':sha(origin/'kernel/notebook.ipynb'),'worker_sha256':sha(origin/'input/public-worker.py'),'tests_result_sha256':sha(HERE/'tests-result.json'),'common_sha256':sha(HERE/'common.py'),'source_delta':['scripts/v23_soup.py','scripts/v20_g1_evaluate.py','spec.json','reference.json'],'raw_parents':[p[3] for p in parents],'scope':'Registered uniform soup public preparation only; no public output or GPU launch approval','producer_metrics_read':False}
 write(BUS/'C'/('v27C-'+job(key)+'-plan.json'),report)
 work=HERE/'exports'/job(key,'merge');plan=load(work/'plan.local.json');epre=load(work/'preflight.json');manifest=load(work/'source/release.json')
 assert plan['spec']==pre['checkpoint_spec'] and plan['model']==public['model'] and plan['asr']['files_sha256']==plan['spec']['asr_sha256']
 assert plan['session']=='V27' and plan['job']==job(key,'merge') and plan['training'] is False and plan['mode']=='merge'
 assert plan['hard_wall_seconds']==3600 and plan['physical_gpu_hour_cap']==2
 assert epre['public_sha256'] is None and epre['public_score'] is None and epre['public_plan_sha256']==pre['plan_sha256']
 assert manifest['reference_public_sha256'] is None and manifest['checkpoint_spec_sha256']==public['pins']['spec.json'] and manifest['status']=='source-only' and 'models' not in manifest
 expected=dict(load(BASE/'source/release.json')['source_sha256'])
 for name in SOURCES:expected['package/'+name]=public['pins'][name]
 expected['package/scripts/v281_export_worker.py']=sha(HERE/'export_remote.py')
 assert manifest['source_sha256']==expected;verify_files(work/'source',expected)
 nb=load(work/'notebook.ipynb');assert len(nb['cells'])==1;code=''.join(nb['cells'][0]['source']);compile(code,'<export-check>','exec')
 tree=ast.parse(code);assignments={n.targets[0].id:n.value for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
 assert ast.literal_eval(assignments['plan'])==plan
 payload=json.loads(zlib.decompress(base64.b64decode(ast.literal_eval(assignments['payload'].args[0].args[0].args[0]))))
 assert payload['release'].encode()==(work/'source/release.json').read_bytes()
 assert "root/'package/scripts/v281_export_worker.py'" in code and "CUDA_VISIBLE_DEVICES='0'" in code
 packed=ROOT/'.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib';assert sha(packed)==payload['baseline_plan_sha256']
 assert restore(payload,packed,work/'checker-roundtrip')==manifest;verify_files(work/'checker-roundtrip',expected)
 assert epre['kernels']==kernels and epre['datasets']==load(BASE/'preflight.json')['datasets']
 assert epre['account']==REGISTRY[key]['export_account'] and epre['session']=='V27'
 report={'time':now().isoformat(),'verdict':'GO','job':job(key,'merge'),'public_job':job(key),'plan_sha256':sha(work/'plan.local.json'),'preflight_sha256':sha(work/'preflight.json'),'notebook_sha256':sha(work/'notebook.ipynb'),'source_release_sha256':sha(work/'source/release.json'),'public_plan_sha256':pre['plan_sha256'],'source_files_rehashed':len(expected),'parent_count':len(parents),'scope':'Speculative v281 export transport, no selection/output/parity/image approval','producer_metrics_read':False}
 for name in ('plan','notebook','source_release'):assert report[name+'_sha256']==epre[name+'_sha256']
 write(BUS/'C'/('v27C-'+job(key,'merge')+'-plan.json'),report);print(json.dumps({'candidate':key,'public_and_export':'GO','parents':len(parents)}))
if __name__=='__main__':
 key,mode=sys.argv[1:];assert key in REGISTRY
 if mode=='prepare':public_plan(key);export(key)
 elif mode=='check':checker(key)
 else:raise ValueError(mode)
