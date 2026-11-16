import sys,torch
from common import ROOT,HERE
sys.path.insert(0,str(ROOT/'tests'))
from test_v23_soup import SoupNumericalTests
from peft.tuners.lora.layer import LoraLayer
x=SoupNumericalTests();x.setUp()
try:
 m=x.load(0)
 for stage in ('before','after'):
  if stage=='after':m.load_adapter(x.adapters[1],adapter_name='soup_1',is_trainable=False)
  for name,l in m.named_modules():
   if isinstance(l,LoraLayer):print(stage,name,l.weight.dtype,[(n,l.lora_A[n].weight.dtype,l.lora_B[n].weight.dtype,l.scaling[n]) for n in l.lora_A])
finally:x.doCleanups()
