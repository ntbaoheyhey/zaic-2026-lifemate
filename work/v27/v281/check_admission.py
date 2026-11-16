import ast,json
from common import ROOT,HERE,sha,write,now
src=(HERE/'admission.py').read_text();tree=ast.parse(src);compile(src,'admission','exec')
calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='live_admission'];assert len(calls)==1
assert isinstance(calls[0].args[5],ast.BinOp) and isinstance(calls[0].args[5].op,ast.Div) and ast.literal_eval(calls[0].args[5].right)==2
assert {k.arg:ast.unparse(k.value) for k in calls[0].keywords}=={'next_deadline':'next_deadline','new_kernel':'new_kernel','concurrency_path':'concurrency_path'}
assert "quota<hours+1" in src and "document['claims']" in src and "kaggle_claims.BUSY" in src
assert 'edit_claims' not in src and 'kernels_push' not in src
log=(HERE/'admission-tests-r02.log').read_text();assert 'Ran 3 tests' in log and log.rstrip().endswith('OK')
write(ROOT/'outputs/handoff/v22/C/v27C-v281-admission-units.json',{'time':now().isoformat(),'verdict':'GO','admission_sha256':sha(HERE/'admission.py'),'runner_sha256':sha(HERE/'push.py'),'tests_sha256':sha(HERE/'test_admission.py'),'test_log_sha256':sha(HERE/'admission-tests-r02.log'),'claims_source_sha256':sha(ROOT/'scripts/kaggle_claims.py'),'scope':'Idle-only wrapper preserves exhaustive inventory, real wall deadline and full physical cap plus1h quota; no concurrency or claim edits','producer_metrics_read':False})
print('GO idle pair admission with separate wall/physical units')
