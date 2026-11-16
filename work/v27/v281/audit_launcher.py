"""Separate source audit of scoped B launch inheritance; no external action."""
import ast,hashlib,json
from common import ROOT,HERE,B,sha,write,now
for name in ('launch_public.py','launch_merge.py'):
 src=(HERE/name).read_text();tree=ast.parse(src);compile(src,name,'exec')
 assert 'V27LB' not in src and 'V27B-NOW' not in src and 'LB2A' not in src and 'A2LB' not in src
 calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call)]
 admission=[n for n in calls if isinstance(n.func,ast.Name) and n.func.id=='live_admission'];assert len(admission)==1
 assert ast.literal_eval(admission[0].args[3])=='V27'
 assert {k.arg for k in admission[0].keywords}>={'next_deadline','new_kernel','concurrency_path'}
 assert "assert not (launch / 'push-attempt.json').exists()" in src
 assert "assert result.get('versionNumber') == 1" in src
 assert 'private' in src and 'sharing' in src or 'privacy' in src
 assert "gpu_hours_estimate" in src and 'physical_gpu_hour_cap' in src
 assert '95 * 2**30' in src
 assert "kernels_push" in src
assert 'Ran 3 tests' in (HERE/'launch-tests.log').read_text() and (HERE/'launch-tests.log').read_text().rstrip().endswith('OK')
report={'time':now().isoformat(),'verdict':'GO','scope':'Scoped M/V27 launcher source and host tests; actual launch still requires fresh full inventory/quota/access','source_sha256':{n:sha(HERE/n) for n in ('launch_public.py','launch_merge.py','export_remote.py','test_launch.py')},'inherited_public_launcher_sha256':sha(B/'launch_pilot_pair_r02.py'),'inherited_export_launcher_sha256':sha(B/'launch_export.py'),'tests_log_sha256':sha(HERE/'launch-tests.log'),'producer_metrics_read':False,'claims_module_sha256':sha(ROOT/'scripts/kaggle_claims.py')}
write(ROOT/'outputs/handoff/v22/C/v27C-v281-launcher-source.json',report)
print(json.dumps({'verdict':'GO','scope':report['scope']}))
