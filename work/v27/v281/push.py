"""Run unchanged checked launcher with separately checked idle pair admission."""
import importlib.util,sys
from common import HERE,ROOT,REGISTRY,job,load,sha
import admission
key,kind=sys.argv[1:];assert key in REGISTRY and kind in ('public','merge')
check=load(ROOT/'outputs/handoff/v22/C/v27C-v281-admission-units.json');assert check['verdict']=='GO'
assert check['admission_sha256']==sha(HERE/'admission.py') and check['runner_sha256']==sha(HERE/'push.py')
name='launch_'+('public' if kind=='public' else 'merge');path=HERE/(name+'.py')
audit=load(ROOT/'outputs/handoff/v22/C/v27C-v281-launcher-source.json');assert audit['verdict']=='GO' and audit['source_sha256'][path.name]==sha(path)
spec=importlib.util.spec_from_file_location('v281_pushing',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.live_admission=admission.live_admission
if kind=='public':module.main(key,'push')
else:sys.argv=[str(path),job(key,'merge'),'--execute'];module.main()
