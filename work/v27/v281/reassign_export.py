"""Preserve an unpushed export plan while replacing its busy account assignment."""
import copy,sys
from common import ROOT,HERE,load,sha,write,now
work=HERE/'exports/v27b-s81-merge-01';cp=ROOT/'outputs/handoff/v22/C';old=cp/'v27C-v27b-s81-merge-01-plan.json';prior=work/'preflight.before-account-r02.json';target=work/'preflight.json'
assert not (work/'launch/push-attempt.json').exists()
assert not any(c['job']=='v27b-s81-merge-01' for c in load(ROOT/'outputs/handoff/kaggle-claims.json')['claims'])
if sys.argv[1]=='produce':
 assert sha(target)==load(old)['preflight_sha256'];assert not prior.exists();prior.write_bytes(target.read_bytes())
 pre=load(target);assert pre['account']=='acc15';pre['account']='acc4';target.write_text(__import__('json').dumps(pre,indent=2)+'\n')
 write(work/'account-reassignment-r02.json',{'time':now().isoformat(),'from':'acc15','to':'acc4','reason':'Unrelated unclaimed live GPU session onacc15; preserve it','prior_preflight_sha256':sha(prior),'current_preflight_sha256':sha(target),'inventory_evidence':'work/v27/v281/acc15-inventory-143621.json','GPU_push_attempted':False})
else:
 assert sys.argv[1]=='check';before=load(prior);after=load(target);assert before['account']=='acc15' and after['account']=='acc4';before['account']='acc4';assert before==after
 review=load(old);assert review['verdict']=='GO' and review['preflight_sha256']==sha(prior)
 for name,key in [('plan.local.json','plan_sha256'),('notebook.ipynb','notebook_sha256'),('source/release.json','source_release_sha256')]:assert sha(work/name)==review[key]
 assert 'acc4' in load(ROOT/'outputs/handoff/v22/LANES.json')['lanes']['M']['accounts']
 review.update(time=now().isoformat(),preflight_sha256=sha(target),prior_plan_checker_sha256=sha(old),account_reassignment='acc15 toacc4 only; same model/source/notebook; full fresh launch admission required',producer_metrics_read=False)
 write(cp/'v27C-v27b-s81-merge-01-plan-r02.json',review)
 print('GO unpushed s81 export account reassignment')
