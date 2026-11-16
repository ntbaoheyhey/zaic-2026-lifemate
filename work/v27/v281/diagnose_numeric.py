import sys,torch
from common import ROOT,HERE,runtime
sys.path.insert(0,str(ROOT/'tests'))
from test_v23_soup import SoupNumericalTests
from v208_merge_probe import merge_without_embedding_drift
x=SoupNumericalTests();x.setUp()
try:
 parents=[merge_without_embedding_drift(x.load(i)) for i in range(2)]
 for budget in (7,4096):
  actual=runtime().merge_soup(x.load(0),x.adapters[1],chunk_elements=budget)
  for name,a in actual.named_parameters():
   p=[dict(m.named_parameters())[name] for m in parents];e=torch.stack([t.float() for t in p]).mean(0).half();mask=a!=e
   if mask.any():print(name,'budget',budget,'mismatches',mask.sum().item(),'of',a.numel(),'max',torch.max(torch.abs(a-e)).item(),'actual',a[mask][:5].tolist(),'expected',e[mask][:5].tolist())
finally:x.doCleanups()
