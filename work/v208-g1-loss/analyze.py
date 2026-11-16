import base64,collections,datetime,hashlib,json,math,statistics
from pathlib import Path
step_path=Path('outputs/kaggle/v20-g1-b-02/collected/fit/steps.jsonl')
plan_path=Path('kaggle/jobs/v20-g1-b-02/plan.local.json')
plan=json.loads(plan_path.read_text());messages=[json.loads(x) for x in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()]
source={x['id']:x for x in messages}
steps=[json.loads(x) for x in step_path.read_text().splitlines()]
assert len(steps)==len(source)==3267 and set(source)=={x['source'] for x in steps}
prior=0
for r in steps:
 r['step_seconds']=r['seconds']-prior;prior=r['seconds']
 s=source[r['source']];r['kind']=s['kind'];r['masked']=s['function_masked']
def describe(rs):
 finite=[r for r in rs if not r['skipped'] and math.isfinite(r['loss'])]
 return {'n':len(rs),'skips':sum(r['skipped'] for r in rs),'loss_mean':statistics.mean(r['loss'] for r in finite),'loss_median':statistics.median(r['loss'] for r in finite),'grad_median':statistics.median(r['grad_norm'] for r in finite),'masked':sum(r['masked'] for r in rs),'kind_counts':dict(collections.Counter(r['kind'] for r in rs)),'median_step_seconds':statistics.median(r['step_seconds'] for r in rs),'lr_start':rs[0]['lr'],'lr_end':rs[-1]['lr']}
windows=[]
for i in range(0,len(steps),250):
 rs=steps[i:i+250];entry={'attempts':[i+1,i+len(rs)],**describe(rs),'strata':{}}
 for kind,masked in sorted({(x['kind'],x['masked']) for x in rs}):
  a=[x for x in rs if x['kind']==kind and x['masked']==masked]
  entry['strata'][kind+('-masked' if masked else '-native')]=describe(a)
 windows.append(entry)
report={'time':datetime.datetime.now().astimezone().isoformat(),'inputs_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [step_path,plan_path]},'sources':len(source),'windows':windows,'aggregate':describe(steps),'decision':'Investigate the rise after LR warmup before changing continuation;source mixtures are confounders,not repeated-example loss curves. No held-out data or inference.','gpu_hours':0}
Path('work/v208-g1-loss/curve.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps([{k:x[k] for k in ['attempts','loss_mean','loss_median','grad_median','masked','kind_counts','lr_start','lr_end']} for x in windows],indent=2))
