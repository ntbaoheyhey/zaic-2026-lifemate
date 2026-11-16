import sys,torch
from common import ROOT,runtime
sys.path.insert(0,str(ROOT/'tests'))
from test_v23_soup import SoupNumericalTests
from v208_merge_probe import merge_without_embedding_drift
from peft.tuners.lora.layer import LoraLayer
x=SoupNumericalTests();x.setUp()
try:
 a=x.load(0);b=x.load(1);m=x.load(0);m.load_adapter(x.adapters[1],adapter_name='soup_1',is_trainable=False)
 for (name,l) in m.named_modules():
  if isinstance(l,LoraLayer):
   la=dict(a.named_modules())[name];lb=dict(b.named_modules())[name]
   print(name,'base',torch.equal(l.weight,la.weight),torch.equal(l.weight,lb.weight))
   for k,other in [('default',la),('soup_1',lb)]:
    da=l.get_delta_weight(k);db=other.get_delta_weight('default');dc=(l.lora_B[k].weight.float() @ l.lora_A[k].weight.float())*l.scaling[k]
    print(k,'A',torch.equal(l.lora_A[k].weight,other.lora_A['default'].weight),'B',torch.equal(l.lora_B[k].weight,other.lora_B['default'].weight),'delta',torch.equal(da,db),torch.equal(da,dc),da.dtype)
 parents=[merge_without_embedding_drift(a),merge_without_embedding_drift(b)]
 for name,l in m.named_modules():
  if isinstance(l,LoraLayer):
   target=name.removeprefix('base_model.model.')+'.weight'
   vals=[]
   for k,pa in zip(('default','soup_1'),parents):
    value=l.weight.clone();value.add_(l.get_delta_weight(k).half());expected=dict(pa.named_parameters())[target]
    print(target,k,'merged_diff',(value!=expected).sum().item(),'max',(value-expected).abs().max().item())
    vals.append(value)
   expected=torch.stack([dict(pa.named_parameters())[target].float() for pa in parents]).mean(0).half()
   d=l.weight.clone();runtime().copy_uniform(d,vals);print(target,'avg_diff',(d!=expected).sum().item())
finally:x.doCleanups()
