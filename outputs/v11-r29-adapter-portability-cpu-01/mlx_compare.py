import hashlib,importlib.metadata,inspect,json
from pathlib import Path
import numpy as np
import mlx.core as mx
from mlx import nn
from mlx_lm.tuner.lora import LoRALinear
from lifemate.run_io import atomic_json,timestamp
mx.set_default_device(mx.cpu)
root=Path('outputs/v11-r29-adapter-portability-cpu-01');metadata=json.loads((root/'torch-reference.json').read_text());arrays=np.load(root/'torch-reference.npz');results=[]
def rel(a,b):return float(np.linalg.norm(a.astype('float64')-b.astype('float64'))/max(np.linalg.norm(a.astype('float64')),1e-12))
for case in metadata['cases']:
 tag=case['tag'];get=lambda key:arrays[f'{tag}_{key}'];weight=get('weight');dtype=mx.float32 if case['dtype']=='fp32' else mx.float16
 base=nn.Linear(weight.shape[1],weight.shape[0],bias=False);base.weight=mx.array(weight,dtype=dtype)
 layer=LoRALinear.from_base(base,r=case['rank'],scale=case['alpha']/case['rank'],dropout=0.0)
 layer.lora_a=mx.array(get('a').T);layer.lora_b=mx.array(get('b').T);layer.eval()
 x=mx.array(get('input'),dtype=dtype);y=layer(x);base_y=base(x);mx.eval(y,base_y)
 result={**case,'base_relative_l2':rel(get('base_output'),np.array(base_y)),'output_relative_l2':rel(get('output'),np.array(y)),'output_max_abs':float(np.max(np.abs(get('output').astype('float64')-np.array(y).astype('float64'))))}
 result['pass']=result['base_relative_l2']<=1e-3 and result['output_relative_l2']<=(1e-6 if case['dtype']=='fp32' else 1e-3);results.append(result)
source=Path(inspect.getfile(LoRALinear));h=hashlib.sha256(source.read_bytes()).hexdigest()
report={'time':timestamp(),'gate_pass':all(r['pass'] for r in results),'cases':results,'versions':{k:importlib.metadata.version(k) for k in ['mlx','mlx-lm','numpy']},'mlx_source_sha256':h,'scope':'Synthetic CPU actual module output comparison only; excludes quantized main model, GPU arithmetic and agent quality','quality_claim':False,'candidate_saved':False}
atomic_json(root/'report.json',report);print(json.dumps({'gate_pass':report['gate_pass'],'cases':len(results),'max_fp32':max(r['output_relative_l2'] for r in results if r['dtype']=='fp32'),'max_fp16':max(r['output_relative_l2'] for r in results if r['dtype']=='fp16')}))
