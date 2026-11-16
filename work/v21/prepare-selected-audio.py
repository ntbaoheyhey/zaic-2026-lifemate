import json,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from v21_selected import prepare
from v208_g1_eval_worker import validate_plan
from v20_g1_evaluate import sha
repo=Path.cwd()
for parent,job in [('v21-r1-seg01','v21-r1-selected-a152-01'),('v21-c2-seg01-r02','v21-c2-selected-a152-01')]:
 out=repo/'kaggle/jobs'/job
 pre=prepare(repo,repo/'kaggle/jobs'/parent/'plan.local.json',repo/'outputs/kaggle'/parent/'collected',repo/'outputs/handoff/v20'/(parent+'-verdict'),out,alpha=1.0)
 plan=json.loads((out/'plan.local.json').read_text());validate_plan(plan)
 assert plan['panels']=={'A152':152} and plan['training'] is False
 ready={'passed':True,'job':job,'selected_parent':parent,'alpha':1.0,'plan_sha256':sha(out/'plan.local.json'),'source_contract':'existing validated v21_selected; first A152 for current best','no_repeated_inference':True}
 (out/'cpu-preflight.json').write_text(json.dumps(ready,indent=2)+'\n')
 print(json.dumps({'job':job,'ready':True,'cap_hours':pre['estimate_hours'],'panels':plan['panels']}),flush=True)
