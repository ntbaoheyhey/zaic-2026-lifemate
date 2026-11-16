"""Status-only check of exact owned W4b jobs; no claim mutation or collection."""
import sys,json
from common import ROOT,HERE,REGISTRY,job,load,write,now
sys.path.insert(0,str(ROOT/'outputs/handoff/v22/A/g1/operations-source-v1'))
from v25_collect import authenticate
claims=load(ROOT/'outputs/handoff/kaggle-claims.json')['claims'];jobs={job(k,m) for k in REGISTRY for m in ('public','merge')};jobs.update(r['job'] for r in load(HERE/'parity-registry.json')['jobs']);rows=[]
for c in claims:
 if c['job'] not in jobs or c['status'] in ('done','failed','cancelled'):continue
 api=authenticate(ROOT,c['account']);status=str(api.kernels_status(c['kernel_slug']).status).split('.')[-1]
 rows.append({'job':c['job'],'account':c['account'],'status':status,'time':now().isoformat()})
print(json.dumps(rows))
write(HERE/('status-'+now().strftime('%H%M%S')+'.json'),rows)
