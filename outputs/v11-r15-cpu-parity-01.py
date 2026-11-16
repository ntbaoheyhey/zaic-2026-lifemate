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
from mlx_lm.models.gated_delta import gated_delta_ops

out = Path('outputs/v11-r15-cpu-parity-01.json')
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

cases = [
    ('mild_short', 7, 0.2, 1, False),
    ('mild_chunk', 64, 0.2, 1, False),
    ('mild_tail', 96, 0.2, 1, False),
    ('mild_multichunk', 128, 0.2, 1, False),
    ('strong', 96, 4, 1, False),
    ('extreme', 128, 20, 1, False),
    ('beta_zero', 64, 0.2, 0, False),
    ('beta_double', 96, 0.2, 2, False),
    ('zero_gate', 64, 0.2, 1, True),
]
rows = []
started = time.monotonic()
for name, T, decay, beta_scale, zero_gate in cases:
    mx.random.seed(2026)
    q, k = [mx.random.normal((1,T,2,8)) for _ in range(2)]
    q = q / mx.sqrt(mx.sum(q*q,axis=-1,keepdims=True)+1e-6) / math.sqrt(8)
    k = k / mx.sqrt(mx.sum(k*k,axis=-1,keepdims=True)+1e-6)
    v = mx.random.normal((1,T,4,6))
    g = mx.exp(-mx.random.uniform(shape=(1,T,4))*decay)
    if zero_gate:
        g = mx.where(mx.arange(T)[None,:,None] % 11 == 0, 0, g)
    beta = mx.random.uniform(shape=(1,T,4))*beta_scale
    state = mx.random.normal((1,4,6,8))*0.3
    args = (q,k,v,g,beta,state)
    mx.eval(args)
    def make(fn):
        def loss(*x):
            y,s = fn(*x)
            return mx.mean(y*y) + mx.mean(s*s)
        return loss
    yref,sref = gated_delta_ops(*args)
    ref_grad = mx.grad(make(gated_delta_ops), argnums=tuple(range(6)))(*args)
    mx.eval(yref,sref,ref_grad)
    for number, fn in functions.items():
        tick = time.monotonic()
        y,s = fn(*args, chunk_size=64)
        grads = mx.grad(make(fn), argnums=tuple(range(6)))(*args)
        mx.eval(y,s,grads)
        diffs = {'output':rel(y,yref),'state':rel(s,sref),**{f'grad_{n}':rel(a,b) for n,a,b in zip(['q','k','v','g','beta','state'],grads,ref_grad)}}
        finite = all(value is not None for value in diffs.values())
        passed = finite and max(diffs.values()) <= 1e-3
        rows.append(dict(case=name,pr=number,T=T,decay=decay,differences=diffs,finite=finite,gate_pass=passed,seconds=time.monotonic()-tick))
        print(json.dumps(dict(case=name,pr=number,finite=finite,gate_pass=passed,max_relative=max(diffs.values()) if finite else None)),flush=True)
summary = {number:dict(cases=sum(r['pr']==number for r in rows),passed=sum(r['pr']==number and r['gate_pass'] for r in rows),failed=[r['case'] for r in rows if r['pr']==number and not r['gate_pass']]) for number in functions}
atomic_json(out,dict(time=timestamp(),device='cpu',runtime='isolated process;installed packages unchanged',packages={n:importlib.metadata.version(n) for n in ['mlx','mlx-lm']},elapsed_seconds=time.monotonic()-started,criterion='finite outputs/state/all6inputgradients and each relativeL2<=1e-3;synthetic fp32 only',summary=summary,details=rows,input_sha256=inputs,scope='No model loading, no GPU/model quality or performance claim. Default unmerged PR chunk64 is screened as-is; no tuning to heldout.'))
print(json.dumps(summary),flush=True)
