from common import ROOT,HERE,load
from pathlib import Path
print('Plans',[(p.parent.name,p.stat().st_size) for p in (ROOT/'outputs/kaggle').glob('v27b-s8*/launch/plan.local.json')])
p=ROOT/'outputs/handoff/kaggle-claims.json';c=load(p)['claims'];print('active',[(r['job'],r['account'],r['status']) for r in c if r['status'] not in ('done','cancelled','failed','released','error')])
