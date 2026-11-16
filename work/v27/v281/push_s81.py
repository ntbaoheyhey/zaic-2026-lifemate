"""Push s81 once on the independently checked acc19-only continuation."""
import importlib.util
from common import ROOT,HERE,load,sha
import admission
review=load(ROOT/'outputs/handoff/v22/C/v27C-v281-s81-account-source-r03.json');assert review['verdict']=='GO'
path=HERE/'launch_s81_account.py';assert review['source_sha256']==sha(path)
check=load(ROOT/'outputs/handoff/v22/C/v27C-v281-admission-units.json');assert check['verdict']=='GO' and check['admission_sha256']==sha(HERE/'admission.py')
assert not any(c['job']=='v27b-s81-public-01' for c in load(ROOT/'outputs/handoff/kaggle-claims.json')['claims'])
spec=importlib.util.spec_from_file_location('v281_s81_launch',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.live_admission=admission.live_admission;m.main('s81','push')
