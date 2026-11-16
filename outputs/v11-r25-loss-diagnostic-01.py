"""Matched tiny32 numeric diagnostic only;no optimizer or saved adapter."""
import json,math,time
from pathlib import Path
import mlx.core as mx
import numpy as np
from mlx import nn
from mlx.utils import tree_flatten
from mlx_lm import load
from mlx_lm.tuner.utils import linear_to_lora_layers
from r11_mlx_backward_probe import configure_training_mode,lora_configuration
from r11_rationalize import digest,verify_model
from lifemate.run_io import atomic_json,timestamp
job='v11-r25-loss-diagnostic-01';out=Path('outputs')/job
owner=json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text());assert owner['session']=='R' and owner['job']==job
assert not json.loads(Path('outputs/train-state.json').read_text())['user_paused'];out.mkdir(exist_ok=False)
r={'job':job,'started_at':timestamp(),'status':'running','source_sha256':digest(__file__),'source_evidence':'outputs/v11-r25-loss-source-01/source.json','no_optimizer_or_candidate':True,'gate_effect':'diagnostic only;old failure unchanged, no length advance'};atomic_json(out/'run.json',r)
t0=time.monotonic()
try:
 r['model_identity']=verify_model(Path('models/v10-d-main-4bit'))
 model,tok=load('models/v10-d-main-4bit',lazy=False,trust_remote_code=False);model.freeze();mx.random.seed(2026);linear_to_lora_layers(model,1,lora_configuration(1)['lora_parameters']);mx.eval(model.parameters())
 baseline={k:np.array(v) for k,v in tree_flatten(model.trainable_parameters())}
 base=tok.encode('Hãy bật đèn phòng khách và báo lại kết quả. ',add_special_tokens=False);tokens=(base*(32//len(base)+1))[:32];batch=mx.array([tokens]);inputs,targets=batch[:,:-1],batch[:,1:];mask=mx.arange(1,32)>=16
 def loss(logits,fp32=False):
  values=nn.losses.cross_entropy(logits.astype(mx.float32) if fp32 else logits,targets)
  return (values*mask).astype(mx.float32).sum()/mask.sum()
 def call(m,fp32=False):
  logits=m(inputs);return loss(logits,fp32),(logits,)
 def difference(a,b):
  a,b=np.asarray(a,dtype=np.float64),np.asarray(b,dtype=np.float64)
  return {'max_abs':float(np.max(np.abs(a-b))),'relative_l2':float(np.linalg.norm(a-b)/max(np.linalg.norm(a),1e-12)),'exact':bool(np.array_equal(a,b))}
 runs=[];reference=None
 for mode in ['eval','frozen-prefix']:
  model.eval() if mode=='eval' else configure_training_mode(model,True)
  for fp32 in [False,True]:
   (plain,(plain_logits,))=call(model,fp32);mx.eval(plain,plain_logits)
   (gradvalue,(grad_logits,)),gradient=nn.value_and_grad(model,call)(model,fp32)
   mx.eval(gradvalue,grad_logits,gradient)
   fixed_plain=loss(grad_logits,fp32);fixed_grad,logitgradient=mx.value_and_grad(lambda x:loss(x,fp32))(grad_logits);mx.eval(fixed_plain,fixed_grad,logitgradient)
   flat={k:np.array(v.astype(mx.float32)) for k,v in tree_flatten(gradient)}
   n=math.sqrt(sum(float(np.square(v.astype(np.float64)).sum()) for v in flat.values()))
   ref=reference if reference is not None else np.array(plain_logits)
   runs.append({'mode':mode,'fp32_loss':fp32,'plain_loss':plain.item(),'autodiff_loss':gradvalue.item(),'loss_relative':abs(plain.item()-gradvalue.item())/max(abs(plain.item()),1e-12),'fixed_logits_plain_loss':fixed_plain.item(),'fixed_logits_autodiff_loss':fixed_grad.item(),'logits_plain_vs_autodiff':difference(np.array(plain_logits),np.array(grad_logits)),'logits_vs_initial_reference':difference(ref,np.array(plain_logits)),'logits_dtype':str(plain_logits.dtype),'gradient_l2':n,'gradient_finite':all(np.isfinite(v).all() for v in flat.values())})
   np.savez(out/f'gradients-{mode}-fp32{int(fp32)}.npz',**flat)
   if reference is None:reference=np.array(plain_logits)
 r.update(status='complete',runs=runs,adapters_unchanged=all(np.array_equal(baseline[k],np.array(v)) for k,v in tree_flatten(model.trainable_parameters())))
except BaseException as e:\n r.update(status='failed',error=repr(e));raise
finally:
 r.update(finished_at=timestamp(),elapsed_seconds=time.monotonic()-t0);atomic_json(out/'run.json',r)
print(json.dumps({k:v for k,v in r.items() if k!='model_identity'}),flush=True)
