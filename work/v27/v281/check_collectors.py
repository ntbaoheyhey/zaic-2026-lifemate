"""Separate small-file collector/measurement boundary inspection."""
import ast,json
from common import ROOT,HERE,sha,write,now
for n in ('collect_public.py','collect_merge.py','measure.py'):
 s=(HERE/n).read_text();ast.parse(s);compile(s,n,'exec');assert 'V27LB' not in s and 'V27B-NOW' not in s and 'LB2A' not in s and 'A2LB' not in s
s=(HERE/'collect_merge.py').read_text();assert "provenance['soup_parents'] == soup_runtime().parent_specs(spec)" in s
assert 'metadata_selection(files)' in s and 'fetch_metadata' in s
s=(HERE/'measure.py').read_text();assert 'validate_bindings(' in s and 'raw.assemble(' in s and 'raw.all_scored()' in s
assert 'maximum<98' in s and "run['watchdog_seconds']==50" in s and "run['samples']==317" in s
assert "'public_score':None" in s and "'NOT_RUN_OPTIONAL_W4B'" in s
log=(HERE/'collector-tests.log').read_text();assert 'Ran 2 tests' in log and log.rstrip().endswith('OK')
write(ROOT/'outputs/handoff/v22/C/v27C-v281-collectors-preparation.json',{'time':now().isoformat(),'verdict':'GO','scope':'Bounded collection and raw public checking preparation only; actual outputs not yet available','source_sha256':{n:sha(HERE/n) for n in ('collect_public.py','collect_merge.py','measure.py','test_collectors.py')},'test_log_sha256':sha(HERE/'collector-tests.log'),'producer_metrics_read':False})
print('GO collection and public checker preparation')
