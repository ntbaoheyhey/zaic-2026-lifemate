import ast, base64, copy, datetime, gzip, hashlib, importlib.util, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, 'scripts')
from kaggle_claims import edit_claims
from v19_train_core import validate_config, validate_rows, source_weights
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(p.read_text())
root=Path('outputs/handoff/v19');old=Path('outputs/kaggle/v193-r2-scale8-pilot-01');out=old/'results-core'
proposal=root/'r2-scale8-manifest-repair-v193-01';proposal.mkdir(exist_ok=True)
nb=load(old/'kernel/notebook.ipynb');outer=''.join(nb['cells'][0]['source']);tree=ast.parse(outer)
assignment=next(n for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='source' for t in n.targets))
source=ast.literal_eval(assignment.value);st=ast.parse(source)
def variable(name):
 return ast.literal_eval(next(n.value for n in st.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)))
files,pins=variable('files'),variable('pins');payload={n:gzip.decompress(base64.b64decode(v)) for n,v in files.items()}
assert all(sha(v)==pins[n] for n,v in payload.items())
pre=load(old/'preflight.json');provenance=load(out/'input-provenance.json');config=json.loads(payload['config.json']);manifest=json.loads(payload['research-manifest.json'])
assert sha((old/'kernel/notebook.ipynb').read_bytes())==pre['notebook_sha256']
assert provenance['files_sha256']==pre['files_sha256']==pins and provenance['audit_sha256']==pre['audit_sha256']
assert not provenance['evaluation_labels_uploaded'] and not provenance['initial_or_final_states_uploaded']
mismatches=[n for n,h in manifest['files_sha256'].items() if sha(payload[n])!=h]
assert mismatches==['config.json']
base=load(out/'base-source.json');assert all(base[k]==config['model'][k] for k in ['repo_id','revision'])
assert base['files_sha256']==load(Path('outputs/kaggle/v193-r2-original-pilot-01/results-core/base-source.json'))['files_sha256']
wall=load(out/'wall-result.json');assert wall['exit_code']==1 and not wall['complete']
assert not (out/'training').exists() and 'Input hash mismatch' in (out/'training.log').read_text()
claim=next(c for c in load(Path('outputs/handoff/kaggle-claims.json'))['claims'] if c['job']==old.name)
gpu=claim['quota_at_claim']-claim['quota_remaining_after']
terminal={'job':old.name,'remote_status':claim['last_remote_status'],'wall':wall,'input_provenance_verified':True,'base_hashes_verified':True,'nested_manifest_valid':False,'mismatched_files':mismatches,'expected_config_sha256':manifest['files_sha256']['config.json'],'actual_config_sha256':pins['config.json'],'training_started':False,'optimizer_attempts':0,'checkpoints':0,'eligible_for_remote_evaluation_setup':False,'model_quality_measured':False,'weights_downloaded':False,'gpu_hours_actual':gpu,'failure_reason':'Prepared scale8 payload updated config.json but kept the original research-manifest config hash; exact pinned trainer input verification stopped before model loading or optimizer work.','automatic_retry_authorized':False}
(out/'local-audit.json').write_text(json.dumps(terminal,indent=2)+'\n')
manifest['files_sha256']['config.json']=pins['config.json']
fixed_payload=dict(payload);fixed_payload['research-manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
with tempfile.TemporaryDirectory(prefix='r2-manifest-cpu-') as t:
 stage=Path(t)
 for n,v in payload.items():
  p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(v)
 spec=importlib.util.spec_from_file_location('frozen_kaggle_inputs',stage/'scripts/kaggle_inputs.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 try:mod.verify_files(stage,'research-manifest.json')
 except ValueError as e:assert str(e)=='Input hash mismatch';old_reproduced=True
 else:raise AssertionError('Original mismatch did not reproduce')
 (stage/'research-manifest.json').write_bytes(fixed_payload['research-manifest.json'])
 mod.verify_files(stage,'research-manifest.json')
 validate_config(config);rows=[json.loads(l) for l in payload['pairs.jsonl'].decode().splitlines()];validate_rows(rows,config);weights=source_weights(rows,config)
 assert len(rows)==480 and config['initial_loss_scale']==8
 assert sum(weights)>0
newfiles=dict(files);newpins=dict(pins)
newfiles['research-manifest.json']=base64.b64encode(gzip.compress(fixed_payload['research-manifest.json'],mtime=0)).decode();newpins['research-manifest.json']=sha(fixed_payload['research-manifest.json'])
lines=source.splitlines(True)
for name,val in [('files',newfiles),('pins',newpins)]:
 node=next(n for n in st.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets));assert node.lineno==node.end_lineno;lines[node.lineno-1]=name+'='+repr(val)+'\n'
newjob='v193-r2-scale8-pilot-02'
newsource=''.join(lines).replace(old.name,newjob)
marker="config=json.loads((bundle/'config.json').read_text())"
assert newsource.count(marker)==1
newsource=newsource.replace(marker,"sys.path.insert(0,str(bundle/'scripts'))\nfrom kaggle_inputs import verify_files\nverify_files(bundle,'research-manifest.json')\n"+marker)
compile(newsource,'scale8-manifest-fixed-inner','exec')
outerlines=outer.splitlines(True);assert assignment.lineno==assignment.end_lineno
outerlines[assignment.lineno-1]=outerlines[assignment.lineno-1][:assignment.col_offset]+'source='+repr(newsource)+'\n'
newouter=''.join(outerlines);compile(newouter,'scale8-manifest-fixed-outer','exec')
newnb=copy.deepcopy(nb);newnb['cells'][0]['source']=newouter.splitlines(True)
new=Path('outputs/kaggle')/newjob;(new/'kernel').mkdir(parents=True,exist_ok=True)
(new/'kernel/notebook.ipynb').write_text(json.dumps(newnb,indent=2)+'\n')
meta=load(old/'kernel/kernel-metadata.json');meta.update(id='<KAGGLE_OWNER>/zaic26-'+newjob,title='ZAIC26 '+newjob);(new/'kernel/kernel-metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
changed=[n for n in payload if payload[n]!=fixed_payload[n]];assert changed==['research-manifest.json']
report={'time':datetime.datetime.now().astimezone().isoformat(),'job':newjob,'prepared_not_launched':True,'launch_authorized':False,'old_failure_reproduced':old_reproduced,'frozen_verify_files_passes':True,'complete_payload_files':len(payload),'changed_payload_files':changed,'config_and_480_rows_byte_identical':True,'training_code_byte_identical':True,'base_pins_identical':True,'all_training_and_quality_gates_unchanged':True,'extra_launcher_check':'Run the same verify_files before install/download; identical check remains in trainer.','previous_attempt_gpu_hours':gpu,'new_attempt_gpu_hours_cap':4,'one_attempt_only':True,'retry_reason':'Startup manifest bookkeeping defect; no training occurred. Existing approval was one attempt, no automatic retry.','notebook_sha256':sha((new/'kernel/notebook.ipynb').read_bytes()),'config_sha256':pins['config.json'],'pairs_sha256':pins['pairs.jsonl'],'research_manifest_sha256':newpins['research-manifest.json']}
(proposal/'cpu-audit.json').write_text(json.dumps(report,indent=2)+'\n')
newpre=copy.deepcopy(pre);newpre.update(job=newjob,notebook_sha256=report['notebook_sha256'],files_sha256=newpins,proposal_only=True,launch_authorized=False,manifest_repair_audit_sha256=sha((proposal/'cpu-audit.json').read_bytes()),only_payload_change='research-manifest.json config hash corrected; all training/config/data bytes unchanged')
(new/'preflight.json').write_text(json.dumps(newpre,indent=2)+'\n')
(proposal/'PROPOSAL.md').write_text('''# Scale8 startup manifest repair
The approved first scale8 attempt stopped before model loading or training: the inner research manifest still pinned the original scale128 configuration. The outer payload correctly pinned scale8. The failure consumed %.6f GPU-hours; no optimizer step or checkpoint exists.

The prepared second notebook changes only the nested research-manifest configuration hash. All 480 decisions, configuration, training code, source balance, base revision and quality gates remain byte-identical. The launcher also runs the pinned file verifier before dependency installation or model download. CPU execution reproduces the original failure and passes the corrected complete bundle.

Request one additional attempt, up to 4 GPU-hours, from fresh base. Require 60 attempts/60 updates, no skips, one pass, 10800 training / 14400 wall seconds, A152 >=34.393463, zero execution errors, fixed S2/public >=33.25 and replication gates. No automatic retry. The previous one-attempt approval is consumed; this notebook is prepared but not submitted.
'''%gpu)
with edit_claims(handoff='research/lifemate/V19-NOW.md') as doc:
 c=next(c for c in doc['claims'] if c['job']==old.name);c.update(gpu_hours_actual=gpu,gpu_hours_basis='Exclusive account quota difference',result_evidence=str(out/'local-audit.json'),training_started=False,selection_eligible=False,retry_authorized=False,failure_reason=terminal['failure_reason'])
print(json.dumps({'terminal':{k:terminal[k] for k in ['optimizer_attempts','gpu_hours_actual','mismatched_files']},'proposal':report},indent=2))
