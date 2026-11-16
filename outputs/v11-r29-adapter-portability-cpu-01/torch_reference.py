import importlib.metadata,json
from pathlib import Path
import numpy as np
import torch
from peft.tuners.lora.layer import Linear
root=Path('/work/outputs/v11-r29-adapter-portability-cpu-01')
rng=np.random.default_rng(2026);arrays={};records=[]
for index,(dim,output,rank,alpha) in enumerate([(64,128,4,4),(128,64,4,4),(64,32,4,4),(64,64,4,8)]):
 for name,dtype in [('fp32',torch.float32),('fp16',torch.float16)]:
  tag=f'case{index}_{name}';base=torch.nn.Linear(dim,output,bias=False,dtype=dtype)
  w=rng.normal(0,0.1,(output,dim)).astype('float32');a=rng.normal(0,0.1,(rank,dim)).astype('float32');b=rng.normal(0,0.1,(output,rank)).astype('float32');x=rng.normal(0,1,(3,7,dim)).astype('float32')
  with torch.no_grad():base.weight.copy_(torch.tensor(w,dtype=dtype))
  layer=Linear(base,'default',r=rank,lora_alpha=alpha,lora_dropout=0.0,bias=False)
  layer.lora_A['default'].to(torch.float32);layer.lora_B['default'].to(torch.float32)
  with torch.no_grad():layer.lora_A['default'].weight.copy_(torch.tensor(a));layer.lora_B['default'].weight.copy_(torch.tensor(b))
  layer.eval();inp=torch.tensor(x,dtype=dtype)
  with torch.no_grad():y=layer(inp);base_y=layer.base_layer(inp)
  for key,value in [('input',inp),('weight',base.weight),('a',layer.lora_A['default'].weight),('b',layer.lora_B['default'].weight),('output',y),('base_output',base_y)]:arrays[f'{tag}_{key}']=value.detach().cpu().numpy()
  records.append({'tag':tag,'rank':rank,'alpha':alpha,'scale':layer.scaling['default'],'dtype':name})
np.savez(root/'torch-reference.npz',**arrays)
(root/'torch-reference.json').write_text(json.dumps({'cases':records,'versions':{k:importlib.metadata.version(k) for k in ['torch','peft','transformers','numpy']},'scope':'CPU synthetic actual PEFT Linear; random nonzero adapters, no main model or training'},indent=2))
print(json.dumps({'cases':len(records),'parameters':'synthetic only'}))
