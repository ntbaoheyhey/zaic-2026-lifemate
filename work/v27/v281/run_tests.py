import importlib.util,json,os,sys,unittest
from common import ROOT,HERE,sha,write,now
lock=ROOT/'outputs/handoff/mac-model.lockdir'
lock.mkdir()
try:
 (lock/'v281-fixture.json').write_text(json.dumps({'pid':os.getpid(),'time':now().isoformat(),'purpose':'tiny CPU soup numerical fixtures only'}))
 import test_runtime
 suite=unittest.defaultTestLoader.loadTestsFromModule(test_runtime)
 result=unittest.TextTestRunner(verbosity=2).run(suite)
 record={'time':now().isoformat(),'successful':result.wasSuccessful() and not result.skipped,'tests_run':result.testsRun,'skipped':len(result.skipped),'runtime_sha256':{n:sha(HERE/'runtime'/n) for n in ('v23_soup.py','v20_g1_evaluate.py')},'test_sha256':sha(HERE/'test_runtime.py')}
 write(HERE/('tests-result.json' if record['successful'] else 'tests-failed-r01.json'),record)
 if not record['successful']:sys.exit(1)
finally:
 (lock/'v281-fixture.json').unlink();lock.rmdir()
