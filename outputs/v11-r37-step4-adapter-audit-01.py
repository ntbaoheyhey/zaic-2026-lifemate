import json
from pathlib import Path
import numpy as np
from safetensors.numpy import load_file
from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest

out=Path('outputs/v11-r37-step4-adapter-audit-01.json');assert not out.exists()
paths=[Path('outputs/v11-r5-main-h150-complete-01/predictions.jsonl'),Path('outputs/v11-r5-step4-h150-e5-30s-01.jsonl')]
a,b=[{r['id']:r for r in read_jsonl(p)} for p in paths];assert a.keys()==b.keys() and len(a)==150
adapters={};loaded={}
for step in [4,8]:
 path=Path(f'outputs/v11-r5-cuda-pilot01-step{step}-mlx-01/adapters.safetensors');paths.append(path)
 weights=load_file(path);loaded[step]=weights;rows=[]
 for name,w in sorted(weights.items()):
  if not name.endswith('.lora_a'):continue
  other=name[:-1]+'b';A=np.asarray(w,dtype=np.float64);B=np.asarray(weights[other],dtype=np.float64)
  # Frobenius norm of A@B without materializing the full weight delta.
  square=float(np.trace((A.T@A)@(B@B.T)))
  assert square>0 and np.isfinite(square)
  rows.append({'module':name.removesuffix('.lora_a'),'A_norm':float(np.linalg.norm(A)),'B_norm':float(np.linalg.norm(B)),'B_nonzero':int(np.count_nonzero(B)),'delta_frobenius_norm':square**.5,'delta_rank_at_most':A.shape[1]})
 assert len(rows)==7
 adapters[str(step)]={'modules':rows,'tensors':len(weights),'parameters':sum(w.size for w in weights.values())}
source=Path('../../.venv-full/lib/python3.11/site-packages/mlx_lm/tuner/utils.py')
paths.extend([source,Path('scripts/r11_evaluate_adapter.py'),Path('tests/test_r11_evaluate_adapter.py')])
report={'time':timestamp(),'samples':150,'same_call_sequences':sum(a[sid]['tool_calls']==b[sid]['tool_calls'] for sid in a),'same_entire_predictions':sum(a[sid]==b[sid] for sid in a),'adapters':adapters,'step4_step8_changed_tensors':sum(not np.array_equal(loaded[4][k],loaded[8][k]) for k in loaded[4]),'installed_loader_source':'checks every supplied key exists among actual LoRA leaves and verifies shape before model.load_weights(strict=False); incompatible keys raise','existing_test_evidence':'tests/test_r11_evaluate_adapter.py actualCPUstockloader changes synthetic predictions and resets cache;passed in full790 suite','input_sha256':{str(p):digest(p) for p in [*paths,Path(__file__)]},'scope':'Nonzero lowrank tensor delta and loader/key/source audit; not runtime4B activation/logit trace. Identical predictions do not prove inactive adapters or sufficient training. Do not change fixedstep8.'}
atomic_json(out,report)
print(json.dumps({k:report[k] for k in ['samples','same_call_sequences','same_entire_predictions','step4_step8_changed_tensors']},ensure_ascii=False))
print('step4_delta_norms',[round(x['delta_frobenius_norm'],8) for x in adapters['4']['modules']])
print('step8_delta_norms',[round(x['delta_frobenius_norm'],8) for x in adapters['8']['modules']])
