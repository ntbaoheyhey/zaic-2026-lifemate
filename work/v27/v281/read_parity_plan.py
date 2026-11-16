from common import ROOT,load
p=load(ROOT/'outputs/release/v26-s2-pre/proof1-pre-v27/v27b-proof1-pre-p50-p0-01.plan.json')
print({k:v for k,v in p.items() if k not in ('spec','model','packages')})
