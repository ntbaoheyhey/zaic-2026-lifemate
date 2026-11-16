"""CPU dtype/head-shape follow-up; no model weights or shared Mac device."""
import importlib.metadata
import inspect
import json
import math
import os
import time
from pathlib import Path

import mlx.core as mx
import numpy as np
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest
from r11_chunked_gdn import gated_delta_chunkwise
from mlx_lm.models.gated_delta import compute_g, gated_delta_ops, normalize_qk

mx.set_default_device(mx.cpu)
out = Path('outputs/v11-r16-fp16-cast-diagnostic-01.json')
assert not out.exists()
cfgpath = Path('models/v10-d-main-4bit/config.json')
cfg = json.loads(cfgpath.read_text())['text_config']
Hk, Hv, Dk, Dv = [cfg[k] for k in ['linear_num_key_heads','linear_num_value_heads','linear_key_head_dim','linear_value_head_dim']]
cases = [('tiny-mild',64,.2,2,4,8,6),('tiny-extreme',128,20,2,4,8,6),('actual-heads-short',32,.2,Hk,Hv,Dk,Dv),('actual-heads-ragged',96,.2,Hk,Hv,Dk,Dv),('actual-heads-strong',96,4,Hk,Hv,Dk,Dv),('actual-heads-underflow',128,100,Hk,Hv,Dk,Dv)]
def relative(a,b):
 a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
 if not np.isfinite(a).all() or not np.isfinite(b).all():return None
 return float(np.linalg.norm(a-b)/max(np.linalg.norm(b),1e-12))
def widened_sequential(q,k,v,g,beta,state):
 dtype=q.dtype
 y,s=gated_delta_ops(q.astype(mx.float32),k.astype(mx.float32),v.astype(mx.float32),g.astype(mx.float32),beta.astype(mx.float32),state)
 return y.astype(dtype),s

def objective(fn):
 def call(q,k,v,a,b,A_log,dt_bias,state):
  y,s=fn(q,k,v,compute_g(A_log,a,dt_bias),mx.sigmoid(b),state)
  # fp32 objective avoids output-square underflow; both arms are identical.
  return mx.mean(y.astype(mx.float32)**2)+mx.mean(s*s)
 return call
rows=[];start=time.monotonic()
for dtype in [mx.float16]:
 for name,T,scale,hk,hv,dk,dv in cases:
  mx.random.seed(2026)
  q,k=[mx.random.normal((1,T,hk,dk)).astype(dtype) for _ in range(2)]
  q,k=normalize_qk(q,k,inv_scale=dk**-.5,eps=1e-6)
  v=mx.random.normal((1,T,hv,dv)).astype(dtype)
  a,b=[mx.random.normal((1,T,hv)).astype(dtype) for _ in range(2)]
  A_log=mx.log(mx.ones((hv,))*scale).astype(dtype)
  dt_bias=mx.ones((hv,),dtype=dtype)
  state=mx.random.normal((1,hv,dv,dk))*.3
  args=(q,k,v,a,b,A_log,dt_bias,state);mx.eval(args)
  reference=objective(gated_delta_ops)
  candidate=objective(gated_delta_chunkwise)
  rl,rg=mx.value_and_grad(reference,argnums=tuple(range(8)))(*args)
  cl,cg=mx.value_and_grad(candidate,argnums=tuple(range(8)))(*args)
  wl,wg=mx.value_and_grad(objective(widened_sequential),argnums=tuple(range(8)))(*args)
  mx.eval(rl,rg,cl,cg,wl,wg)
  cast_comparison={label:{'loss':relative(loss,wl),**{n:relative(x,y) for n,x,y in zip(['q','k','v','a','b','A_log','dt_bias','state'],grad,wg)}} for label,loss,grad in [('original',rl,rg),('candidate',cl,cg)]}
  diffs={'loss':relative(cl,rl),**{n:relative(x,y) for n,x,y in zip(['q','k','v','a','b','A_log','dt_bias','state'],cg,rg)}}
  norms={n:float(np.linalg.norm(np.asarray(y,dtype=float))) for n,y in zip(['q','k','v','a','b','A_log','dt_bias','state'],rg)}
  finite=all(v is not None for v in diffs.values())
  row=dict(case=name,dtype=str(dtype),shape=[1,T,hk,hv,dk,dv],scale=scale,differences=diffs,reference_norms=norms,gate_pass=finite and max(diffs.values())<=1e-3)
  row['widened_sequential_comparison']=cast_comparison
  rows.append(row)
  print(json.dumps({k:row[k] for k in ['case','dtype','gate_pass']}|{'max_relative':max(diffs.values()) if finite else None,'original_vs_widened':max(cast_comparison['original'].values()),'candidate_vs_widened':max(cast_comparison['candidate'].values())}),flush=True)
paths=[Path(__file__),Path('scripts/r11_chunked_gdn.py'),cfgpath,Path(os.path.relpath(inspect.getfile(gated_delta_ops)))]
result=dict(time=timestamp(),elapsed_seconds=time.monotonic()-start,device='cpu',model_loaded=False,threshold=1e-3,details=rows,passed=sum(r['gate_pass'] for r in rows),cases=len(rows),input_sha256={str(p):digest(p) for p in paths},scope='Diagnostic widens sequential q/k/v/beta toFP32 before recurrence and casts output back identically. Widened reference is an explanatory arm only, never a substituted passing control. Original failures remain binding;no tolerance/model/runtime change.')
atomic_json(out,result)
print(json.dumps({'passed':result['passed'],'cases':result['cases'],'seconds':result['elapsed_seconds']}),flush=True)
