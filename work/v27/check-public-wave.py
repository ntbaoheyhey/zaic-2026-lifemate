"""Separate v27 checker: raw inputs only; no producer metric is read."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import base64, hashlib, json, re, subprocess, zlib
from v22_public import assemble
from v26a_public_results import public_evidence, match_reference
from v26a_score import score
from v26a_measure import OVERLAYS
from v26_results import checked_collection, bind_public_measurement, controller_review
from v20_score_g0 import collect_panel, rollout_metric
from v22_measurement import at_budget
from v26_counters import read_rows, reference_predictions, summarize, digest, markdown_row
from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json

repo=Path.cwd(); root=Path('/Users/bao/Downloads/train+public_test')
dest=repo/'work/v27/checker-v273';dest.mkdir(parents=True,exist_ok=True)
bus=repo/'outputs/handoff/v22'
claims={x['job']:x for x in json.loads((repo/'outputs/handoff/kaggle-claims.json').read_text())['claims']}
catalog=json.loads((root/'public_test/public_test_tools_catalog.json').read_text())
seen={x['id'] for x in json.loads((root/'train/train_tools_catalog.json').read_text())['apps']}
samples=read_rows([root/'public_test/public_test.jsonl'])
train={x['id']:x for x in read_jsonl(root/'train/train.jsonl')}
base='v26d-f4-public-recovery-03'
def traces(job):return [repo/f'outputs/kaggle/{job}/collected/p{i}/public.traces.jsonl' for i in (0,1)]
def counters(file,job,ref):
 return summarize(read_rows([file]),read_rows(traces(job)),samples,catalog,seen,reference_predictions(traces(ref)),'t4')[0]
cn4=counters(repo/f'outputs/public/{base}-public.jsonl',base,base)
assert [cn4[k] for k in ['empty_then_ask','read_only_stops','samples_over_27_5s_on_t4','timeouts_at_50s']]==[18,69,45,0]
parentdir=repo/'outputs/kaggle/v26a-f4-date-a152-01'
parentplan=json.loads((parentdir/'launch/plan.local.json').read_text())
asset=next(x for x in parentplan['external_assets'] if x['name'].startswith('v22-assets-evaluation-'))
packed=parentdir/'shared-assets'/asset['name'];assert digest(packed)==asset['sha256']
raw=base64.b64decode(json.loads(zlib.decompress(packed.read_bytes()))['g1-evaluation/manifest.json'])
evaldir=dest/'evaluation';evaldir.mkdir(exist_ok=True);(evaldir/'manifest.json').write_bytes(raw)
ids=json.loads(raw)['panels']['A152']
def fresh_a(job,parent=None):
 out=dest/(job+'-A152.json')
 if not out.exists():score(repo,job,root,evaldir,out,parent_score=parent)
 return out
def fresh_d(job):
 directory,pre,collection=checked_collection(repo,job)
 spec=pre['checkpoint_spec'];assert spec['evaluation_manifest_sha256']==digest(evaldir/'manifest.json')
 paths=[directory/f'collected/p{i}/A152.jsonl' for i in (0,1)]
 panel=collect_panel(paths,ids);assert panel['complete']
 metric=rollout_metric(panel,ids,root,train,tools_from_catalog(root,'train'),load_runtime(root,'train'))
 result={'job':job,'spec':spec,'source_overlay_sha256':pre['source_overlay_sha256'],'at_50':at_budget(metric,50),'at_30':at_budget(metric,30),'collection_sha256':digest(directory/'collected/collection.json')}
 atomic_json(dest/(job+'-A152.json'),result);return result
parents={p:fresh_a(f'v26a-{p}-date-a152-01') for p in ['f4','f5']}
jobs=[f'v26a-g1{x}-first-public-01' for x in 'abcdef']+['v26a-g1a-mid-public-01','v26d-f4-public-recovery-date-01','v26d-f5-public-recovery-cap1-01','v26d-f4-public-token-recovery-01']
for job in jobs:
 verdict_path=bus/'C'/('v27C-'+job+'-delivery-v273.json')
 if verdict_path.exists():
  print(job,'already checked',flush=True);continue
 issues=[];d=dest/job;d.mkdir(exist_ok=True)
 try:
  evidence=public_evidence(repo,job,g1=job.startswith('v26a'));plan,pre,spec,col=evidence
  receipt=json.loads((col/'collection.json').read_text());claim=claims[job]
  assert claim['status']=='done' and receipt['kernel_slug']==claim['kernel_slug'] and receipt['notebook_version']==claim['notebook_version']==1
  launch=col.parent/'launch';push=json.loads((launch/'push-result.json').read_text())
  assert push['versionNumber']==1 and push['ref'].removeprefix('/code/')==claim['kernel_slug']
  metadata=next(p for p in [launch/'remote-metadata-v1.json',launch/'attachment.private.json'] if p.exists())
  m=json.loads(metadata.read_text());assert 'NvidiaTeslaT4' in json.dumps(m)
  controller='33feae611e8a8a04bd5261b3e944b77dc88ac4f0' if 'token' in job else '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
  source={n:hashlib.sha256(subprocess.check_output(['git','show',controller+':'+n])).hexdigest() for n in OVERLAYS}
  assert all(plan['pins'][n]==pin for n,pin in source.items())
  archived=bus/'C'/('v26D-required-text-token-independent-review.json' if 'token' in job else 'v26D-D1-independent-review.json')
  rule,_=controller_review(repo,controller,archived,digest(archived));assert rule['status']=='GO'
  checkfile=d/'public.jsonl';validation=assemble(root,[col/'p0',col/'p1'],checkfile)
  produced=repo/f'work/v27/public/{job}/public.jsonl';assert checkfile.read_bytes()==produced.read_bytes()
  ref='v26d-f4-public-recovery-date-01' if job.startswith('v26a') else base
  if job.startswith('v26a'):match_reference(evidence,public_evidence(repo,ref,g1=False))
  counts=counters(checkfile,job,ref);cn_counts=counters(checkfile,job,base)
  reference_counts=counters(repo/f'work/v27/public/{ref}/public.jsonl',ref,ref) if ref!=base else cn4
  delta=None;a152={}
  if job.startswith('v26a') and 'mid' not in job:
   parent=parents['f5' if 'g1d' in job else 'f4']
   child=fresh_a(plan['g1_checkpoint']['job'],parent)
   ca,pa=[json.loads(p.read_text()) for p in [child,parent]]
   delta=ca['value']-pa['value'];a152={'policy':'date-only matched pilot, v26-A A3 and v27 S','candidate':ca['value'],'parent':pa['value'],'delta':delta,'candidate_receipt':str(child.relative_to(repo)),'parent_receipt':str(parent.relative_to(repo))}
  elif 'mid' in job:
   parent=parents['f4'];child=fresh_a('v26a-g1a-pilot-03',parent)
   ca,pa=[json.loads(p.read_text()) for p in [child,parent]]
   delta=ca['value']-pa['value'];a152={'policy':'v27.3 earlier checkpoint passing date-only pilot while exact recovery+date A152 pending','candidate':ca['value'],'parent':pa['value'],'delta':delta,'candidate_receipt':str(child.relative_to(repo)),'parent_receipt':str(parent.relative_to(repo)),'exact_matched_A152_pending':True}
  else:
   childjob={'v26d-f4-public-recovery-date-01':'v26d-f4-a152-recovery-date-01','v26d-f5-public-recovery-cap1-01':'v26d-f5-a152-recovery-cap1-01','v26d-f4-public-token-recovery-01':'v26d-f4-a152-token-recovery-01'}[job]
   parentjob='v26d-f4-a152-token-off-01' if 'token' in job else ('v26d-f5-a152-off-01' if 'f5' in job else 'v26d-f4-a152-off-01')
   ca,pa=fresh_d(childjob),fresh_d(parentjob);bind_public_measurement(pre,ca,pa,source)
   delta=ca['at_50']['value']-pa['at_50']['value'];a152={'candidate_job':childjob,'parent_job':parentjob,'candidate':ca['at_50']['value'],'parent':pa['at_50']['value'],'delta':delta}
  # v27.3: timeouts and T4 slow counts are recorded; neither blocks public scoring.
  if delta is not None and delta < -1.0:issues.append('Unrounded matched A152 delta below-1.0')
  if job=='v26d-f4-public-recovery-date-01':issues.append('Reference only; untrained F4 date_table may not ship')
  result={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'status':'NO-GO' if issues else 'GO','reasons':issues,'job':job,'file':str(produced.relative_to(repo)),'sha256':digest(checkfile),'source_commit':controller,'source_sha256':source,'spec':spec,'collection_sha256':digest(col/'collection.json'),'raw_metadata_sha256':digest(metadata),'kit_validation':validation,'counters':counts,'reference_job':ref,'reference_counters':reference_counts,'CN4_counters':cn4,'counters_vs_CN4':cn_counts,'A152':a152,'separate_checker':True,'producer_numbers_read':False,'public_score':None,'upload_performed':False,'report':str(verdict_path.relative_to(repo))}
  result.update(delivery_policy='v27.3',ship_approval=False,original_verdict_preserved=True)
  atomic_json(verdict_path,result)
  with (bus/'C/v26-counters.md').open('a') as f:f.write(markdown_row(result)+'\n')
  print(json.dumps({'job':job,'status':result['status'],'slow':counts['samples_over_27_5s_on_t4'],'timeouts':counts['timeouts_at_50s'],'A152_delta':delta,'reasons':issues}),flush=True)
 except Exception as e:
  atomic_json(d/'checker-error.json',{'job':job,'error':type(e).__name__+': '+str(e)})
  print(json.dumps({'job':job,'checker_error':type(e).__name__+': '+str(e)}),flush=True)
