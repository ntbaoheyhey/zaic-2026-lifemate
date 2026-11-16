"""Same128 stock, FP32 SDPA and documented force_fused diagnostic;no optimizer."""
import json
import math
import time
from pathlib import Path
from unittest.mock import patch
import mlx.core as mx
import numpy as np
from mlx import nn
from mlx.utils import tree_flatten
from mlx_lm import load
from mlx_lm.tuner.utils import linear_to_lora_layers
from completion_loss import exclusive_end_loss
from r11_materialized_prefix import MaterializedPrefixLoss
from r11_mlx_backward_probe import configure_training_mode,lora_configuration
from r11_rationalize import verify_model,digest
from lifemate.run_io import atomic_json,timestamp
job='v11-r27-suffix-diagnostic-01'
out=Path('outputs')/job
owner=json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
assert owner['session']=='R' and owner['job']==job
assert not json.loads(Path('outputs/train-state.json').read_text())['user_paused']
out.mkdir(exist_ok=False)
r={'job':job,'started_at':timestamp(),'status':'running','no_optimizer_or_candidate':True,'source_sha256':digest(__file__),'arms':{}}
atomic_json(out/'run.json',r);started=time.monotonic()
try:
 r['model_identity']=verify_model(Path('models/v10-d-main-4bit'))
 model,tokenizer=load('models/v10-d-main-4bit',lazy=False,trust_remote_code=False)
 model.freeze();mx.random.seed(2026)
 linear_to_lora_layers(model,1,lora_configuration(1)['lora_parameters'])
 mx.eval(model.parameters())
 before={k:np.array(v) for k,v in tree_flatten(model.trainable_parameters())}
 base=tokenizer.encode('Hãy bật đèn phòng khách và báo lại kết quả. ',add_special_tokens=False)
 tokens=(base*(128//len(base)+1))[:128];batch=mx.array([tokens]);lengths=mx.array([[64,128]])
 model.eval();reference,_=exclusive_end_loss(model,batch,lengths);mx.eval(reference);r['stock_loss']=reference.item()
 configure_training_mode(model,True);prefix=MaterializedPrefixLoss(model);prefix.prepare(batch)
 def fp32(q,k,v,*,cache,scale,mask):
  assert cache is None
  return mx.fast.scaled_dot_product_attention(q.astype(mx.float32),k.astype(mx.float32),v.astype(mx.float32),scale=scale,mask=mask).astype(q.dtype)
 def fused(q,k,v,*,cache,scale,mask):
  assert cache is None
  return mx.fast.scaled_dot_product_attention(q,k,v,scale=scale,mask=mask,force_fused=True)
 from mlx_lm.models.qwen3_next import scaled_dot_product_attention as original
 for name,fn in [('original',original),('fp32',fp32),('force_fused',fused)]:
  try:
   with patch('mlx_lm.models.qwen3_next.scaled_dot_product_attention',fn):
    plain,_=prefix.loss(model,batch,lengths)
    (loss,_),grad=nn.value_and_grad(model,prefix.loss)(model,batch,lengths)
    mx.eval(plain,loss,grad)
   flat={k:np.array(v,dtype=np.float64) for k,v in tree_flatten(grad)}
   norm=math.sqrt(sum(float(np.square(v).sum()) for v in flat.values()))
   r['arms'][name]={'plain_loss':plain.item(),'gradient_loss':loss.item(),'loss_relative_to_stock':abs(loss.item()-reference.item())/abs(reference.item()),'plain_relative_to_stock':abs(plain.item()-reference.item())/abs(reference.item()),'finite_gradients':all(np.isfinite(v).all() for v in flat.values()),'gradient_l2':norm}
  except Exception as error:
   r['arms'][name]={'error':repr(error)}
  atomic_json(out/'run.json',r)
 r['adapters_unchanged']=all(np.array_equal(before[k],np.array(v)) for k,v in tree_flatten(model.trainable_parameters()))
 r['status']='complete'
finally:
 r.update(finished_at=timestamp(),elapsed_seconds=time.monotonic()-started);atomic_json(out/'run.json',r)
print(json.dumps({'status':r['status'],'arms':r['arms'],'adapters_unchanged':r.get('adapters_unchanged')}))
