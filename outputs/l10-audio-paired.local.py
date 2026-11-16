from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json,hashlib,statistics
import numpy as np
from lifemate.data import select_rows,tools_from_catalog,load_runtime
from lifemate.evaluate import evaluate_train
job='l10-dynamic-audio152-01'
root=Path('data'); stem=Path('outputs')/job
meta=json.loads(stem.with_suffix('.run.json').read_text()); assert meta['status']=='complete'
pred=[json.loads(s) for s in stem.with_suffix('.jsonl').read_text().splitlines()]
traces={r['id']:r for r in [json.loads(s) for s in stem.with_suffix('.traces.jsonl').read_text().splitlines()]}
rows=select_rows(root,'train','outputs/dev-ab.json','dev-A')
assert len(rows)==len(pred)==len(traces)==152
assert [r['id'] for r in rows]==[r['id'] for r in pred]
metrics=evaluate_train(rows,pred,tools_from_catalog(root,'train'),load_runtime(root,'train'),root,traces)
mp=stem.with_suffix('.metrics.json'); assert not mp.exists();mp.write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n')
oldstem=Path('outputs/v9-p-best-mac-audio152-01')
old=json.loads(oldstem.with_suffix('.metrics.local.json').read_text()); oldmeta=json.loads(oldstem.with_suffix('.run.json').read_text())
assert oldmeta['source_sha256']==meta['source_sha256']
for key in ['manifest_sha256','dataset_sha256','selection_sha256']:assert oldmeta[key]==meta[key],key
for model in ['llm','asr']:
 for key in ['repo_id','revision']:assert oldmeta['models'][model][key]==meta['models'][model][key]
a={r['id']:r for r in old['details']};b={r['id']:r for r in metrics['details']};assert a.keys()==b.keys()
key='score_with_recorded_timeouts';ids=list(a)
delta=np.array([b[i][key]-a[i][key] for i in ids])*100
rng=np.random.default_rng(2026);boot=delta[rng.integers(0,len(ids),size=(10000,len(ids)))].mean(axis=1)
def brief(m):
 ds=m['details'];return {**{k:m[k] for k in ['samples','score','score_with_recorded_timeouts','state_match_rate','timeouts','execution_errors']},'false_empty':sum(x['gold_calls']>0 and x['predicted_calls']==0 for x in ds),'true_empty_n':sum(x['gold_calls']==0 for x in ds),'true_empty_correct':sum(x['gold_calls']==0 and x['predicted_calls']==0 for x in ds),'schema_rejections':sum(x['schema_rejections'] for x in ds),'invalid_hashes':sum(not x['hash_valid'] for x in ds),'mean_elapsed_mac_s':statistics.mean(x['elapsed_seconds'] for x in ds),'samples_elapsed_over30s':sum(x['elapsed_seconds']>30 for x in ds),'mean_calls':statistics.mean(x['predicted_calls'] for x in ds)}
asrA=json.loads(oldstem.with_suffix('.asr.json').read_text());asrB=json.loads(stem.with_suffix('.asr.json').read_text())
result={'control':brief(old),'dynamic_bm25':brief(metrics),'delta_points':float(delta.mean()),'paired_bootstrap95':np.quantile(boot,[.025,.975]).tolist(),'wins':int((delta>1e-9).sum()),'losses':int((delta< -1e-9).sum()),'ties':int((abs(delta)<=1e-9).sum()),'method':'paired bootstrap10000 seed2026 over152same IDs; live-audio60s Mac diagnostic, not30s/A30/T4','core_sha_parity':True,'predictions_sha256':hashlib.sha256(stem.with_suffix('.jsonl').read_bytes()).hexdigest(),'asr_identical':asrA==asrB,'asr_control_keys':len(asrA),'asr_dynamic_keys':len(asrB),'asr_changed_entries':sum(asrA.get(i)!=asrB.get(i) for i in asrA.keys()|asrB.keys()),'subgroups':{}}
for name,subset in [('gold_empty',[i for i in ids if a[i]['gold_calls']==0]),('gold_action',[i for i in ids if a[i]['gold_calls']>0])]:
 result['subgroups'][name]={'n':len(subset),'control_score':100*sum(a[i][key] for i in subset)/len(subset),'bm25_score':100*sum(b[i][key] for i in subset)/len(subset),'contribution_points':100*sum(b[i][key]-a[i][key] for i in subset)/len(ids)}
p=Path('outputs/l10-dynamic-audio-paired-01.json');assert not p.exists();p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
