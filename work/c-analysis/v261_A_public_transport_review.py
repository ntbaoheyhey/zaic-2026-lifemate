import base64, fcntl, hashlib, json, os, subprocess, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
M=Path('/Users/bao/Documents/ChatGPT/zaic');H=M/'outputs/handoff/v22'
load=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
bus=load(H/'A2C.json');notice=bus['v261_first_public_launches'];transport=bus['v261_public_input_transport_copy']
assert sha(M/notice['receipt'])==notice['receipt_sha256'] and sha(M/notice['hardware_receipt'])==notice['hardware_receipt_sha256']
assert sha(M/transport['final_receipt'])==transport['final_receipt_sha256']
launches=load(M/notice['receipt']);copy=load(M/transport['final_receipt']);hardware=load(M/notice['hardware_receipt'])
prior_path=H/'C/v261-g1-checkpoint-binding-review.json';prior={r['arm']:r for r in load(prior_path)['rows']}
root=M/'work/v26a/public-input-copy-v261';manifests=[]
for row in copy['manifest_verification']:
 p=root/'input'/row['manifest'];assert sha(p)==row['sha256'];d=load(p)
 assert d['training_eligible'] is False and d['samples']==317 and len(d['files_sha256'])==row['verified_files']
 total=0
 for name,pin in d['files_sha256'].items():
  f=(p.parent/name).resolve();assert f.is_relative_to(p.parent.resolve()) and sha(f)==pin;total+=f.stat().st_size
 manifests.append({'path':row['manifest'],'sha256':sha(p),'files_rehashed':len(d['files_sha256']),'bytes_rehashed':total,'samples':317,'training_eligible':False})
for target in copy['targets']:
 assert target['private'] and target['version']==1
 for name,pin in target['pinned_manifest_reads'].items():
  assert any(sha(p)==pin for p in (root/target['account']).rglob('manifest.json'))
assert not copy['training_reuse'] and not copy['new_gpu_job'] and not copy['original_resource_changed']
rows=[];overlays=['src/lifemate/grounding_controller.py','src/lifemate/native_agent.py','src/lifemate/pipeline.py','src/lifemate/cli.py','scripts/submission_entrypoint.py']
controller=launches['controller']['commit'];source={n:subprocess.check_output(['git','show',controller+':'+n],cwd=M) for n in overlays}
for row in launches['rows']:
 L=M/row['receipt_directory'];check=prior[row['arm']]
 for name,pin in row['receipt_sha256'].items():assert sha(L/name)==pin
 plan=load(L/'plan.local.json');pre=load(L/'cpu-preflight.json');metadata=load(L/'remote-metadata-v1.json');privacy=load(L/'privacy.json');access=load(L/'source-access.json')
 assert sha(L/'plan.local.json')==pre['plan_sha256'] and pre['passed']
 assert not plan['training'] and not pre['evaluation_labels_uploaded'] and not pre['final_states_uploaded']
 assert pre['samples']==634 and pre['gpu_shards']==2
 assert pre['g1_checkpoint']==plan['g1_checkpoint']
 assert pre['g1_checkpoint']['job']==check['job'] and pre['g1_checkpoint']['sources_seen']==check['sources_seen']
 assert pre['g1_checkpoint']['checkpoint_record_sha256']==check['checkpoint_record_sha256']
 meta=metadata['metadata'];assert meta['isPrivate'] and meta['currentVersionNumber']==metadata['notebook_version']==1 and meta['machineShape']=='NvidiaTeslaT4'
 assert row['source_dataset']==copy['source'] and row['source_dataset'] in meta['datasetDataSources'] and row['source_dataset'] in access['datasets']
 assert copy['dataset'] not in meta['datasetDataSources']
 assert privacy['private'] and privacy['group_editor_verified'] and privacy['attachments_verified'] and access['actual_pinned_reads'] and not access['weights_downloaded']
 assert len(meta['kernelDataSources'])==1 and meta['kernelDataSources'][0].endswith('/zaic26-'+check['job'])
 assert pre['controller_freeze']['commit']==controller and not pre['controller_freeze']['code_frozen']
 assert plan['controller_freeze_sha256']==row['controller_freeze_sha256']
 for i,s in enumerate((plan,plan['paired_shard'])):
  assert s['index']==i and s['input_manifest_sha256']==manifests[i]['sha256']
  for name,encoded in s['files'].items():assert hashlib.sha256(base64.b64decode(encoded,validate=True)).hexdigest()==s['pins'][name]
  for name,raw in source.items():assert base64.b64decode(s['files'][name],validate=True)==raw
  spec=json.loads(base64.b64decode(s['files']['spec.json'],validate=True));assert spec==pre['checkpoint_spec']
  assert spec['checkpoint_record_sha256']==check['checkpoint_record_sha256']
  c=spec['controller'];assert c['recover_empty_search'] and c['date_table'] and not c['untranslated_fallback'] and c['max_recovery_calls']==3 and c['context_limit']==16384
  assert c==load(M/'outputs/kaggle/v26d-f4-public-recovery-date-01/launch/cpu-preflight.json')['checkpoint_spec']['controller']
 rows.append({'arm':row['arm'],'job':row['job'],'checkpoint_job':check['job'],'checkpoint_sources':check['sources_seen'],'launch_receipts_rehashed':len(row['receipt_sha256']),'plan_sha256':pre['plan_sha256'],'checkpoint_record_sha256':check['checkpoint_record_sha256'],'T4_version1_private_metadata_verified':True,'original_input_reused':True,'both_shards_source_and_spec_verified':True,'matched_D_whole_controller_object':True,'public_result_available':(M/'outputs/kaggle'/row['job']/'collected/collection.json').exists()})
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'));deadline=datetime.fromisoformat(notice['time'])+timedelta(minutes=15)
report={'time':now.isoformat(),'status':'GO_EXACT_INPUT_TRANSPORT_AND_SIX_LAUNCH_BINDINGS_ONLY','notice_time':notice['time'],'deadline':deadline.isoformat(),'within_deadline':now<=deadline,'input_copy_report_sha256':transport['final_receipt_sha256'],'launch_report_sha256':notice['receipt_sha256'],'hardware_report_sha256':notice['hardware_receipt_sha256'],'prior_checkpoint_review_sha256':sha(prior_path),'manifests':manifests,'target_manifest_read_receipts_verified':len(copy['targets']),'rows':rows,'controller_commit':controller,'scope':'Local transport bytes and retained launch evidence only. All six actual launches retain the original input, exact reviewed checkpoints and D whole-object early measurement controller. No model loading, remote access or job operation by C. Final outputs and matched D recovery-date reference remain pending; no public quality, delivery or final controller approval. Existing immutable skip-count annotations remain required at collection.','auditor_sha256':sha(Path(__file__))}
out=H/'C/v261A-public-input-and-launch-review.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
entry={'time':report['time'],'status':report['status'],'report':str(out.relative_to(M)),'report_sha256':sha(out),'within_deadline':report['within_deadline'],'deadline':report['deadline'],'jobs_verified':6,'input_files_rehashed':sum(x['files_rehashed'] for x in manifests),'scope':report['scope'],'dependency':'Completed public outputs and exact D recovery-date reference/measurement; inspect checkpoint skips separately when collected.'}
for name in ('C2A','C2D'):
 p=H/(name+'.json')
 with p.with_suffix('.json.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);d=load(p);d['v261_G1_public_launch_review']=entry;d['updated_at']=report['time']
  with tempfile.NamedTemporaryFile('w',dir=p.parent,prefix=p.name+'.',delete=False) as f:json.dump(d,f,indent=2);f.write('\n');tmp=f.name
  os.replace(tmp,p)
print(json.dumps(entry,indent=2))
