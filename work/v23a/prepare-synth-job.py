"""Freeze a reviewed SYNTH snapshot and a CPU-only F4syn job; no GPU action."""
import argparse,json,os,sys
from datetime import datetime
from pathlib import Path
sys.path[:0]=['scripts','src']
from lifemate.run_io import atomic_json
from v22_training import sha
from v23_synth_prepare import prepare
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--account',required=True);args=p.parse_args()
bus=Path('outputs/handoff/v22');load=lambda p:json.loads(Path(p).read_text());account=args.account
allocation=load(bus/'v23A-A2-plan.json');checks=load(bus/'v23A-synth-readiness.json')
assert checks['full_suite']['passed'] and checks['ruff']['passed']
assert account in allocation['F4syn']['candidate_accounts'] and account not in allocation['eval_pool_accounts']+allocation['B_accounts']+allocation['excluded_accounts']
assert account not in [r['account'] for r in load(bus/'A2C.json').get('released_to_C',[])]
for name,pin in checks['source_sha256'].items():assert sha(Path('scripts')/name)==pin
job='v23a-f4syn-seg01';out=Path('kaggle/jobs')/job;manifest_path=bus/'v23A-synth-inputs.json'
assert not out.exists() and not manifest_path.exists(), 'Preserve and reconcile the existing frozen snapshot'
claims=load('outputs/handoff/kaggle-claims.json')['claims'];assert not any(c['job']==job for c in claims)
selected=load(bus/'B2A.json')['asr_final'];stage=Path('work/v23a/synth-launch');stage.mkdir(parents=True,exist_ok=True)
asr=stage/'asr.json';atomic_json(asr,selected);shared=stage/'shared-assets';shared.mkdir(exist_ok=True)
for source in Path('work/v22/wpm-eval/shared-assets').glob('*.zlib'):
    target=shared/source.name
    if not target.exists():os.link(source,target)
    assert sha(source)==sha(target)
report=prepare(Path.cwd(),Path.home()/'Downloads/train+public_test',Path('kaggle/jobs/v22a-f4-fri-seg01/plan.local.json'),Path('outputs/kaggle/v22a-f4-fri-seg01/collected'),out,shared,asr,Path(selected['metadata_path']))
plan=load(out/'plan.local.json');record={'job':job,'account':account,'status':'LOCAL_PREPARED','control_sha256':report['plan_sha256'],'preflight':str(out/'cpu-preflight.json'),'asr_shared_assets':str(shared),'resume':plan['resume'],'segment_index':1,'dataset_sources':[],'batch_snapshot':plan['config']['synth_batch_snapshot'],'public_checkpoint_sources':plan['config']['public_checkpoint_sources']}
atomic_json(manifest_path,{'session':'A','authority':'codex-v23.2-A','arms':{'F4syn':record},'prepared_at':datetime.now().astimezone().isoformat()})
print(json.dumps({'status':'CPU_PREPARED','job':job,'account':account,'rows_by_pool':report['rows_by_pool'],'gpu_jobs_launched':0}))
