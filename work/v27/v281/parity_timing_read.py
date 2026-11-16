from common import ROOT,load
for mode,part in [('p50',0),('p50',1),('p30',0),('p30',1),('notebook',0)]:
 name=f'v27b-c720-{mode}-p{part}-01';base=ROOT/'outputs/kaggle'/name
 print(name)
 for p in base.rglob('wall-result.json'):print(str(p.relative_to(ROOT)),load(p))
