from common import ROOT,load
for name in ('v27b-c720-p50-p0-01','v27b-c720-p50-p1-01','v27b-c720-p30-p0-01','v27b-c720-notebook-p0-01'):
 b=ROOT/'outputs/kaggle'/name
 files=list(b.rglob('*result*.json'))
 print(name,[str(p.relative_to(b)) for p in files][:12])
