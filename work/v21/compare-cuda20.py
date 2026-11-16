"""Compare retained qualification outputs with their exact local I22 reference."""
import base64
import datetime
import hashlib
import json
import sys
from pathlib import Path
repo=Path.cwd();sys.path[:0]=[str(repo/'scripts'),str(repo/'src')]
from v20_score_g0 import collect_panel
from v21_release_smoke import validate
job=sys.argv[1]
assert job in {'v21-solution2-cuda20-02','v21-solution2-cuda20-03'}
collected=repo/'outputs/kaggle'/job/'collected'
output=repo/'outputs/handoff/v20'/(job+'-verdict')
assert not output.exists()
load=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan_path=repo/'kaggle/jobs'/job/'plan.local.json';plan=load(plan_path);validate(plan)
source_plan=repo/'kaggle/jobs/v21-i22-public-p0-r02/plan.local.json'
assert sha(source_plan)==plan['source_plan_sha256']
reference=repo/'outputs/kaggle/v21-i22-public-p0-r02/collected/public.jsonl'
manifest=load(repo/'kaggle/jobs'/job/'selected-input/manifest.json') if (repo/'kaggle/jobs'/job/'selected-input/manifest.json').exists() else None
source_rows=[json.loads(x) for x in reference.read_text().splitlines()]
ids=[r['id'] for r in source_rows[:20]]
assert hashlib.sha256('\n'.join(ids).encode()).hexdigest()==plan['ids_sha256']
provenance=load(collected/'input-provenance.json')
assert provenance['plan_sha256']==sha(plan_path) and provenance['file_pins']==plan['pins']
assert provenance['python_socket_guard'] is True and provenance['source_plan_sha256']==plan['source_plan_sha256']
panel=collect_panel([collected/'public.jsonl'],ids)
assert panel['complete'] and panel['expected']==20
traces={r['id']:r for r in (json.loads(x) for x in reference.with_suffix('.traces.jsonl').read_text().splitlines())}
differences=[]
for r in source_rows[:20]:
 actual=panel['predictions'][r['id']]
 if actual!=r:
  a=panel['traces'][r['id']];b=traces[r['id']]
  differences.append({'id':r['id'],'changed_fields':[key for key in sorted(set(r)|set(actual)) if r.get(key)!=actual.get(key)],'reference_seconds':b.get('elapsed_seconds'),'qualification_seconds':a.get('elapsed_seconds'),'reference_timed_out':b.get('timed_out'),'qualification_timed_out':a.get('timed_out'),'reference_stop':b.get('stop_reason'),'qualification_stop':a.get('stop_reason'),'execution_error':a.get('execution_error')})
release=load(collected/'release.json');assert release['status']=='cuda-qualification' and release['best_id'] is None
report={'time':datetime.datetime.now().astimezone().isoformat(),'job':job,'samples':20,'exact_matches':20-len(differences),'differences':differences,'all_predictions_match':not differences,'timeouts':sum(r['timed_out'] for r in panel['traces'].values()),'execution_errors':sum(r['execution_error'] for r in panel['traces'].values()),'reference_sha256':sha(reference),'output_sha256':sha(collected/'public.jsonl'),'plan_sha256':sha(plan_path),'collection_sha256':sha(collected/'collection.json'),'python_socket_guard':True,'os_network_namespace_isolated':False,'shipping_candidate':False,'promotion':False,'gpu_hours_actual':load(collected/'collection.json')['gpu_hours_actual']}
output.mkdir();(output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
