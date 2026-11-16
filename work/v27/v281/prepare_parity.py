"""Bind checked W4b output/export to unchanged VK2 five-mode qualification source."""
import copy,hashlib,json,shutil,sys
from common import ROOT,HERE,job,load,sha,write,now
sys.path.append(str(ROOT/'.worktrees/ship/scripts'))
from v20_g1_evaluate import verify_files
from v24_release_prepare import overlay,restore,notebook
from v26_release_weights import bind_export,MATCHED
from v26_release_config import runtime_selection
from collect_merge import raw_contract

def prepare(key):
 public_job=job(key);export_job=job(key,'merge');bus=ROOT/'outputs/handoff/v22'
 delivery=load(bus/'C'/('v27C-'+public_job+'-delivery-v281.json'));assert delivery['verdict']=='GO' and delivery['separate_checker']
 assert sha(ROOT/delivery['file'])==delivery['sha256'] and delivery['kit_validation']['samples']==634
 check=load(bus/'C'/('v27C-'+export_job+'-export-metadata.json'));actual=raw_contract(export_job)
 assert check['verdict']=='GO' and check['separate_checker'];assert all(check[k]==v for k,v in actual.items())
 exported=load(HERE/'exports'/export_job/'collected/release/release.json');terminal=load(HERE/'exports'/export_job/'collected/terminal.json')
 work=HERE/'qualification'/key;assert not work.exists();src=ROOT/'outputs/release/v27-g1d-c720/source-preparation-v279/source';prior=load(src/'release.json')
 assert prior['status']=='source-only';verify_files(src,prior['source_sha256'])
 current=copy.deepcopy(prior)
 for k in MATCHED:current[k]=copy.deepcopy(exported[k])
 current.update(reference_public_sha256=delivery['sha256'],reference_status='W4b exact checked public; score pending or separately recorded',training_reproduction='W4b complete reproduction dossier required before seal')
 release=bind_export(current,exported,check['release_sha256']);source=work/'source';source.mkdir(parents=True)
 for name,pin in release['source_sha256'].items():
  dest=source/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/name,dest);assert sha(dest)==pin
 write(source/'release.json',release)
 selected=runtime_selection(source,release,require_models=False)['controller'];assert selected['recover_empty_search'] and selected['date_table'] and selected['max_recovery_calls']==3 and not selected['untranslated_fallback']
 base=ROOT/'.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01';packed=base/'input/p0-plan.zlib'
 payload=overlay(source,packed,load(base/'cpu-preflight.json')['shards'][0]['packed_sha256']);assert restore(payload,packed,work/'roundtrip')==release;verify_files(work/'roundtrip',release['source_sha256'])
 write(work/'payload.json',payload)
 proof_root=ROOT/'outputs/release/v26-s2-pre/proof1-pre-v27';proof=load(proof_root/'v27b-proof1-pre-p50-p0-01.plan.json');assert proof['policy']=='v26-B'
 # Account/cap admissions are deliberately separate and must precede each final notebook.
 registry=[r for r in load(HERE/'parity-registry.json')['jobs'] if r['candidate']==key];jobs=[]
 for row in registry:
  plan=copy.deepcopy(proof);plan.update(source_commit=release['source_commit'],job=row['job'],mode=row['mode'],shard=row['shard'],seconds=row['seconds'],qualified_release_sha256=sha(source/'release.json'),reused_model_release_sha256=check['release_sha256'],D_controller_freeze_required=True,v27_authorization='USER-APPROVED v28.1 W4b')
  plan.pop('hard_wall_seconds',None);plan.pop('physical_gpu_hour_cap',None)
  write(work/(row['job']+'.template.json'),plan);jobs.append({**row,'template_sha256':sha(work/(row['job']+'.template.json'))})
 record={'time':now().isoformat(),'status':'SOURCE_BOUND_AWAIT_CAP_ACCOUNT_AND_SEPARATE_CHECKER','candidate':key,'source_commit':release['source_commit'],'controller_commit':release['controller_commit'],'source_release_sha256':sha(source/'release.json'),'payload_sha256':sha(work/'payload.json'),'reference_public_sha256':delivery['sha256'],'public_delivery_checker_sha256':sha(bus/'C'/('v27C-'+public_job+'-delivery-v281.json')),'export_checker_sha256':sha(bus/'C'/('v27C-'+export_job+'-export-metadata.json')),'export_release_sha256':check['release_sha256'],'jobs':jobs,'datasets':load(proof_root/'receipt.json')['datasets'],'kernels':[terminal['kernel_slug']],'GPU_started':False,'models_downloaded':False}
 write(work/'source-receipt.json',record);print(json.dumps({'candidate':key,'status':record['status']}))
if __name__=='__main__':prepare(sys.argv[1])
