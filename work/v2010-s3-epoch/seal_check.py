"""CPU-only synthetic epoch receipt; never a real guard or GPU launch input."""
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
repo=Path.cwd()
code=repo/'.worktrees/train'
sys.path[:0]=[str(code/'scripts'),str(code/'src'),str(code/'tests')]
from test_v2010_epoch_reuse import EpochReuseTests
from v2010_epoch_reuse import sha,selected_gold_ids
from v208_prepare_g1_eval import prepare
from v208_g1_eval_worker import evaluation_modes
real=json.loads((repo/'kaggle/jobs/v20-s3-seg02/plan.local.json').read_text())
fixture=EpochReuseTests()
with tempfile.TemporaryDirectory() as temp:
 root=Path(temp)
 ids,parent,old,guard,bundle,spec=fixture.fixture(root)
 plan=json.loads(parent.read_text())
 for key in ('model','packages','template_sha256'):plan[key]=real[key]
 plan['stability_segment']=True
 for name,encoded in real['files'].items():
  if name.startswith(('scripts/','src/')):
   plan['files'][name]=encoded
   plan['pins'][name]=real['pins'][name]
 fixture.write(parent,plan)
 provenance=json.loads((old/'input-provenance.json').read_text())
 provenance.update(plan_sha256=sha(parent),file_pins=plan['pins'])
 fixture.write(old/'input-provenance.json',provenance)
 fixture.receipt(old)
 boundary=json.loads((guard/'report.json').read_text())
 boundary['plan_sha256']=sha(parent)
 fixture.write(guard/'report.json',boundary)
 manifest=json.loads((bundle/'manifest.json').read_text())
 manifest['files_sha256']={'gold.jsonl':sha(bundle/'gold.jsonl')}
 fixture.write(bundle/'manifest.json',manifest)
 spec.update(asr_sha256={},evaluation_manifest_sha256=sha(bundle/'manifest.json'),training_provenance_sha256=sha(old/'input-provenance.json'))
 def synthetic_spec(*args,**kwargs):
  fixture.write(args[6],spec)
  return dict(spec)
 with patch('v208_prepare_g1_eval.prepare_spec',side_effect=synthetic_spec),patch('v208_prepare_g1_eval.evaluation_rows'):
  pre=prepare(code,parent,old,'adapter',1.0,'untied-merge-cache-i10',root/'eval',evaluation_bundle=bundle,epoch_guard=guard)
 saved=json.loads((root/'eval/plan.local.json').read_text())
 es=json.loads(base64.b64decode(saved['files']['spec.json']))
 assert saved['panels']=={'H150':130,'A152':152}
 assert selected_gold_ids(es,ids)==ids[20:]
 assert evaluation_modes(saved,es)==(('gold','H150'),('audio','A152'))
 assert not any('predictions' in n or n.endswith('messages.jsonl') or 'h20.jsonl' in n for n in saved['files'])
 changed=[]
 for name in real['files']:
  if name.startswith(('scripts/','src/')) and name in saved['files'] and real['files'][name]!=saved['files'][name]:changed.append(name)
 assert changed==['scripts/v20_g1_evaluate.py'],changed
 stage=root/'stage';stage.mkdir()
 for name,encoded in saved['files'].items():
  if name.startswith(('scripts/','src/')):
   path=stage/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(encoded))
 env=dict(os.environ,PYTHONPATH=str(stage/'scripts')+os.pathsep+str(stage/'src'))
 res=subprocess.run([sys.executable,'-c','from v20_g1_evaluate import G1GoldSample; from v2010_epoch_reuse import selected_gold_ids'],cwd=stage,env=env,capture_output=True,text=True)
 assert res.returncode==0,res.stderr
 report={'status':'PASS_CPU_SEALED_FIXTURE','source_pins':len(saved['pins']),'preserved_parent_source_files':sum(n.startswith(('src/','scripts/')) and n not in changed for n in real['files']),'changed_existing_source_files':changed,'new_gold':130,'retained_gold':20,'audio':152,'isolated_imports':True,'synthetic_fixture_only':True,'actual_guard_accepted':False,'actual_job_prepared':False}
 (repo/'work/v2010-s3-epoch/seal-readiness.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report))
