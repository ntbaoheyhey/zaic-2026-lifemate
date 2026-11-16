"""Freeze the independently verified CPU review and collector; no launch action."""
import ast
from datetime import datetime
import difflib
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path('outputs/v13-arch/t053-collector-01')
OUT=Path(__file__).resolve().parent
BASE=Path('outputs/v13-arch/t048-pair-reader-02')
CPU=Path('outputs/v13-eng/t053-cpu-01')
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(timespec='seconds')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
old=json.loads((BASE/'freeze.json').read_text())['files']
for name,pin in old.items():assert sha(BASE/name)==sha(ROOT/'baseline'/name)==pin,name
ordinary=['numerical.py','bindings.py','numeric_contract.py','provenance.py','extra.py','selector_records.py','local_records.py','policy_records.py','creation_records.py','launcher_records.py','live_records.py','utility_records.py']
for name in ordinary:assert sha(ROOT/name)==old[name],name
funcs=lambda p:{n.name:ast.dump(n) for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef)}
a,b=funcs(BASE/'reader.py'),funcs(ROOT/'reader.py')
helpers=[k for k in a if k!='inspect'];assert all(a[k]==b[k] for k in helpers)
changed=[name for name,pin in old.items() if sha(ROOT/name)!=pin]
(ROOT/'integration.diff').write_text(''.join(''.join(difflib.unified_diff((BASE/name).read_text().splitlines(keepends=True),(ROOT/name).read_text().splitlines(keepends=True),fromfile='T048/'+name,tofile='T053/'+name)) for name in changed))
save(ROOT/'preservation.json',{'baseline_files':len(old),'all_baseline_preserved':True,'ordinary_active_files':{name:old[name] for name in ordinary},'ordinary_reader_helpers_ast_unchanged':helpers,'generated_or_routing_changed':changed,'cpu_freeze_sha256':sha(CPU/'freeze.json')})
assert 'Ran 12 tests' in (OUT/'terminal-tests05.log').read_text() and (OUT/'terminal-tests05.log').read_text().rstrip().endswith('OK')
for name,count in [('collector-tests04.log',7),('projection-tests04.log',3)]:
 t=(OUT/name).read_text();assert f'Ran {count} tests' in t and t.rstrip().endswith('OK')
assert json.loads((OUT/'negative-review-final01.json').read_text())['all_refused']
assert json.loads((OUT/'construction-review02.json').read_text())['all_passed']
assert json.loads((OUT/'package-review01.json').read_text())['passed']
files={str(p.relative_to(ROOT)):sha(p) for p in sorted(ROOT.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.name!='freeze.json'}
freeze={'time':now,'ticket':'T-053','scope':'Independent CPU-reviewed generated and terminal evidence reader; actual Linux/CUDA remains pending','files':files,'cpu_freeze_sha256':sha(CPU/'freeze.json'),'baseline_freeze_sha256':sha(BASE/'freeze.json'),'baseline_files_preserved':32,'ordinary_active_files_preserved':12,'tests':22,'source_negative_refusals':339,'construction_join_cases':14,'launch_approved':False}
assert not (ROOT/'freeze.json').exists();save(ROOT/'freeze.json',freeze)
receipts=['initial-verification.json','archived-combined-replay02.json','fresh-01/status.json','fresh-01/copies.json','negative-review-final01.json','package-review01.json','construction-review02.json','collector-validation04.json','collector-tests04.log','projection-tests04.log','terminal-tests05.log','ruff-check04.log']
report={'time':now,'ticket':'T-053','decision':'KEEP exact CPU01 composition and independent collector; account-specific launch preparation allowed, publication and GPU execution pending exact tooling review','accepted_cpu':True,'cpu_freeze':str(CPU/'freeze.json'),'cpu_freeze_sha256':sha(CPU/'freeze.json'),'verified_cpu_files':1345,'verified_source_refs':15,'fresh_source_control_pairs':8,'worker_origins':5,'fresh_focused_tests':23,'cold_warm_pairs':2,'archived_plus_fresh_pair_reviews':4,'failed_first_boundary_preserved':True,'source_negative_refusals':339,'construction_join_cases':14,'collector_tests':22,'collector_freeze':str(ROOT/'freeze.json'),'collector_freeze_sha256':sha(ROOT/'freeze.json'),'collector_files':len(files),'baseline_files_preserved':32,'ordinary_active_files_preserved':12,'ordinary_reader_helpers_ast_unchanged':helpers,'inner_members_unchanged':16,'wheel_closure_unchanged':True,'full_repository_receipt':{'tests':1314,'skips':23,'dedicated_python313_tests':33,'ruff_pass':True,'source':'outputs/v13-eng/t053-cpu-01/validation-status03.json','independently_rerun_full_repository':False},'evidence':{name:sha(OUT/name) for name in receipts},'corrections':['Original draft empty-native mapping refusal corrected only for strict preconstruction absence; original log retained.','Original T048 terminal fixtures were incompatible with T053 schema; explicit T053 fixtures now pass.','Initial construction replay harness selected incomplete intermediate probe paths; corrected to retained complete binding/ledger pairs.','Two interleaved construction ledgers were not serialized by the frozen fixture; fresh source replay retained them without changing the frozen package. Comparison of Python exception argument tuples against JSON lists initially failed; JSON-to-JSON comparison confirms exact caller records without rerunning these jobs.','Inherited historical lint failures are retained; Ruff-check passes all changed/new collector modules. Ordinary baseline bytes remain unchanged.'],'limitations':['Synthetic Linux maps on CPU; actual kernel mapping/device/inode/permission capture unverified.','Artificial device/native body semantics do not establish CUDA or T4 arithmetic.','Terminal routing tests explicitly inject ordinary runtime/selector/mode results; inherited validators remain unchanged.','No model quality, full training readiness, token_mean, 12000-token coverage or A30 latency claim.'],'publication_approved':False,'launch_approved':False,'quality_claim':False,'readiness_granted':False}
save(OUT/'report.json',report)
print({'decision':report['decision'],'collector_sha256':report['collector_freeze_sha256'],'collector_files':len(files),'report_sha256':sha(OUT/'report.json')})
