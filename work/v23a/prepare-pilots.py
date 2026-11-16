"""Prepare the approved 120-source v23.4 pilots without launching GPUs."""
import argparse,base64,copy,json,os,sys
from pathlib import Path
from datetime import datetime
sys.path[:0]=['scripts','src']
from lifemate.run_io import atomic_json
from lifemate.data import load_runtime,read_jsonl
from v22_assets import expand_assets,externalize
from v22_continue import continuation,refresh_evaluation_asr
from v22_jobs import seal,digest
from v22_noisy_switch import refresh_noisy_pools,replacements_from_manifest
from v23_synth_hold import accepted_hold_assets
from v23_synth_prepare import prepare as synth_prepare
from v23_pilot import configure
p=argparse.ArgumentParser(description=__doc__);p.add_argument('variants',nargs='+');args=p.parse_args()
root=Path.cwd();bus=root/'outputs/handoff/v22';load=lambda p:json.loads(Path(p).read_text());data=load(bus/'datasets.json')
manifest_path=bus/'v234-pilot-inputs.json';manifest=load(manifest_path) if manifest_path.exists() else {'session':'A','authority':'codex-v23.4-AB','arms':{},'sources':120,'seconds':5400,'fresh_reference':'P-FRESH-CTL','pilot_cutoff':'2026-11-14T06:45:00+07:00'}
stage=Path('work/v23a/pilots');shared=stage/'shared-assets';shared.mkdir(parents=True,exist_ok=True)
for old in Path('work/v22/wpm-eval/shared-assets').glob('*.zlib'):
 new=shared/old.name
 if not new.exists():os.link(old,new)
 assert digest(new.read_bytes())==digest(old.read_bytes())
asr=load(bus/'B2A.json')['asr_final'];asr_path=stage/'asr-selected.json';atomic_json(asr_path,asr)
first=data['synth_batches'][0];assert first['status']=='AS1_PASS'
hold=read_jsonl(Path(first['hold']));kit=Path.home()/'Downloads/train+public_test'
hold_files=accepted_hold_assets(root,hold)
allocation={'P-CTL':'acc15','P-F4w':'acc16','P-F4syn':'acc19','P-FRESH-CTL':'acc18','P-D1':'acc17','P-D2':'acc17','P-D5':'acc21','P-D4i':'acc21','P-F4-lr-half':'acc18'}
for variant in args.variants:
 assert variant in allocation
 if variant in manifest['arms']:
  print(json.dumps({'arm':variant,'status':'already_prepared'}));continue
 job='v234a-'+variant.lower()+'-01';output=Path('kaggle/jobs')/job
 assert not output.exists()
 if variant in ['P-CTL','P-F4w']:
  plan=continuation(load('kaggle/jobs/v22a-f4-fri-seg01/plan.local.json'),'outputs/kaggle/v22a-f4-fri-seg01/collected',job)
 elif variant=='P-F4syn':
  base=stage/'synth-base'
  assert not base.exists()
  synth_prepare(root,kit,Path('kaggle/jobs/v22a-f4-fri-seg01/plan.local.json'),Path('outputs/kaggle/v22a-f4-fri-seg01/collected'),base,shared,asr_path,Path(asr['metadata_path']))
  plan=load(base/'plan.local.json')
 else:
  original='v22a-f4-fri-seg01' if variant=='P-FRESH-CTL' else 'v22a-'+variant[2:].lower()+'-seg01'
  plan=load(Path('kaggle/jobs')/original/'plan.local.json')
  assert not plan.get('resume')
 plan['job']=job;plan['config']['job']=job
 plan=refresh_evaluation_asr(plan,asr_path,Path(asr['metadata_path']),shared)
 if variant=='P-F4w':
  plan=refresh_noisy_pools(plan,replacements_from_manifest(root,data,plan['config']['arm']),shared,provenance=data['asr'],seed=3)
  plan['config']['arm_name']='F4w'
 plan=expand_assets(plan,shared)
 payloads={k:base64.b64decode(v) for k,v in plan['files'].items()}
 if variant in ['P-CTL','P-F4syn']:
  payloads.update(hold_files);plan['config'].update(synth_hold_bundle='synth-hold',synth_hold_manifest_sha256=digest(hold_files['synth-hold/manifest.json']))
 for name in ['v22_worker.py','v22_training.py','v22_evaluate.py','v22_resume.py','v23_synth_train.py','v23_synth_hold.py']:
  payloads['scripts/'+name]=Path('scripts',name).read_bytes()
 seconds=3600 if variant=='P-FRESH-CTL' else 5400
 plan=configure(plan,sources=120,seconds=seconds,synth_hold=variant in ['P-CTL','P-F4syn'])
 if variant=='P-FRESH-CTL':plan['config']['pilot_panels']=['H20']
 plan['pilot']['variant']=variant
 plan['files']={k:base64.b64encode(v).decode() for k,v in payloads.items()};plan['pins']={k:digest(v) for k,v in payloads.items()}
 plan=externalize(plan,shared);report=seal(plan,payloads['scripts/v22_worker.py'],output)
 report.update(passed=True,pilot=plan['pilot'],planned_updates=plan['config']['planned_updates'],resume=plan.get('resume'),asr=plan['config']['asr_name'],exact_continuation_after_pass=True,weights_downloaded=False)
 atomic_json(output/'cpu-preflight.json',report)
 manifest['arms'][variant]={'job':job,'account':allocation[variant],'status':'LOCAL_PREPARED','control_sha256':report['plan_sha256'],'asr_shared_assets':str(shared),'dataset_sources':[],'segment_index':1,'resume':plan.get('resume'),'pilot':plan['pilot']}
 atomic_json(manifest_path,manifest)
 print(json.dumps({'arm':variant,'job':job,'asr':plan['config']['asr_name'],'sources':120,'hours':seconds/3600,'resume':bool(plan.get('resume'))}),flush=True)
