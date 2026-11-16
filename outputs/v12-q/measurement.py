from pathlib import Path
import json,statistics,hashlib,collections
def read(p):return json.loads(Path(p).read_text())
held=set(read('outputs/v8-r-agent-heldout-150-01/manifest.json')['ids'])
p='outputs/kaggle/v7-b-asr2-epoch-01/payload/training-data/source-partitions.json';a=read(p)
out={'ASR_overlap':{'train':len(held&set(a['train'])),'loss_heldout':len(held&set(a['train-heldout'])),'neither':len(held-set(a['train'])-set(a['train-heldout']))},'conditional_repeat':[]}
for p in ['outputs/v11-p/research18-selection-isolation-01.json','outputs/v11-p/research21-selection-isolation-01.json','outputs/v11-p/research34-mmr-selection-isolation-01.json']:
 d=read(p);s=d['summary']['identical_prompt'];out['conditional_repeat'].append({'source':p,**s,'observed_paired_score_difference_variance':0.0,'limitation':'conditional same-prompt subset; neither independent runs of whole152 nor estimate of between-GPU watchdog variation'})
p=Path('outputs/v12-q/repeat-inventory.json');d=read(p)
d['candidate_groups_rejected']=[{'paths':v,'reason':'Different retrieval arms' if 'kaggle' in v[0] else 'Different oracle interventions'} for v in d.pop('strict_repeat_groups')]
d['verified_independent_same_pipeline_full152_repeat_groups']=0
for r in d['records']:
 for k in ['model','asr']:
  if r.get(k) and r[k].startswith('/'):r[k]='models/'+Path(r[k]).name
out['inventory']=d
Path('outputs/v12-q/measurement.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='inventory'},ensure_ascii=False))
