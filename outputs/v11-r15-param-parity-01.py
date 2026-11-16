"""CPU-only numerical screening of two reviewed, unmerged upstream GDN proposals."""
import ast
import importlib.metadata
import inspect
import json
import math
import os
import time
from pathlib import Path
from typing import Optional, Tuple

import mlx.core as mx
import numpy as np
from lifemate.run_io import atomic_json, timestamp
from r11_rationalize import digest

mx.set_default_device(mx.cpu)
from mlx_lm.models.gated_delta import gated_delta_ops, compute_g

out = Path('outputs/v11-r15-param-parity-01.json')
assert not out.exists()
root = Path('outputs/v11-r15-mlx-sources-01')
functions = {}
inputs = {}
for number, names in [(1870, ['_unit_tri_inv', 'gated_delta_chunkwise']), (2021, ['_tri_inv', 'gated_delta_chunked'])]:
    path = root / f'gated_delta-pr{number}.py'
    tree = ast.parse(path.read_text())
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert [node.name for node in nodes] == names
    # Only inspected pure array functions; do not import or install the proposal.
    namespace = dict(mx=mx, math=math, Optional=Optional, Tuple=Tuple)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    functions[str(number)] = namespace[names[-1]]
    inputs[str(path)] = digest(path)
refpath = Path(os.path.relpath(inspect.getfile(gated_delta_ops)))
inputs[str(refpath)] = digest(refpath)

def rel(actual, reference):
    a, b = np.asarray(actual, dtype=float), np.asarray(reference, dtype=float)
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        return None
    return float(np.linalg.norm(a-b) / max(np.linalg.norm(b), 1e-12))

cases = [('mild',64,0.2),('ragged',96,0.2),('strong',96,4),('extreme',128,20),('underflow',128,100)]
rows=[]
started=time.monotonic()
for name,T,scale in cases:
    mx.random.seed(2026)
    q,k=[mx.random.normal((1,T,2,8)) for _ in range(2)]
    q=q/mx.sqrt(mx.sum(q*q,axis=-1,keepdims=True)+1e-6)/math.sqrt(8)
    k=k/mx.sqrt(mx.sum(k*k,axis=-1,keepdims=True)+1e-6)
    v=mx.random.normal((1,T,4,6))
    a=mx.random.normal((1,T,4))
    b=mx.random.normal((1,T,4))
    A_log=mx.log(mx.ones((4,))*scale)
    dt_bias=mx.ones((4,))
    state=mx.random.normal((1,4,6,8))*0.3
    args=(q,k,v,a,b,A_log,dt_bias,state)
    mx.eval(args)
    def make(fn):
        def forward(q,k,v,a,b,A_log,dt_bias,state):
            g=compute_g(A_log,a,dt_bias)
            beta=mx.sigmoid(b)
            return fn(q,k,v,g,beta,state)
        def loss(*x):
            y,s=forward(*x)
            return mx.mean(y*y)+mx.mean(s*s)
        return forward,loss
    ref_forward,ref_loss=make(gated_delta_ops)
    yr,sr=ref_forward(*args)
    gr=mx.grad(ref_loss,argnums=tuple(range(8)))(*args)
    mx.eval(yr,sr,gr)
    for number,fn in functions.items():
        forward,loss=make(fn)
        y,s=forward(*args)
        grads=mx.grad(loss,argnums=tuple(range(8)))(*args)
        mx.eval(y,s,grads)
        diffs={'output':rel(y,yr),'state':rel(s,sr),**{f'grad_{n}':rel(x,z) for n,x,z in zip(['q','k','v','a','b','A_log','dt_bias','state'],grads,gr)}}
        finite=all(value is not None for value in diffs.values())
        passed=finite and max(diffs.values())<=1e-3
        row=dict(case=name,pr=number,T=T,scale=scale,differences=diffs,finite=finite,gate_pass=passed)
        rows.append(row)
        print(json.dumps(dict(case=name,pr=number,finite=finite,gate_pass=passed,max_relative=max(diffs.values()) if finite else None)),flush=True)
summary={number:dict(cases=sum(r['pr']==number for r in rows),passed=sum(r['pr']==number and r['gate_pass'] for r in rows),failed=[r['case'] for r in rows if r['pr']==number and not r['gate_pass']]) for number in functions}
atomic_json(out,dict(time=timestamp(),device='cpu',runtime='installed actual compute_g and sigmoid parameterization;isolated process,packages unchanged',elapsed_seconds=time.monotonic()-started,criterion='finite outputs/state/all8parametergradients and each relativeL2<=1e-3;synthetic fp32 only',summary=summary,details=rows,input_sha256=inputs,scope='Follow-up to retained raw-g failures;not a threshold revision. No model performance or quality claim.'))
print(json.dumps(summary),flush=True)
