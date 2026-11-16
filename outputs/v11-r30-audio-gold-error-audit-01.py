import json
from collections import Counter,defaultdict
from pathlib import Path
from lifemate.run_io import atomic_json,timestamp
from r11_rationalize import digest
base=Path('outputs/v10-d');paths=[base/n for n in ['main-mac-audio-diagnosis-01.labels.jsonl','main-gold-diagnosis.labels.jsonl']]
audio,gold=[{r['id']:r for r in map(json.loads,p.read_text().splitlines())} for p in paths]
assert len(audio)==len(gold)==152 and audio.keys()==gold.keys()
rows=[{'id':key,'audio_category':audio[key]['category'],'gold_category':gold[key]['category'],'delta':gold[key]['score']-audio[key]['score'],'audio_state':audio[key]['state_match'],'gold_state':gold[key]['state_match']} for key in audio]
wins=[r for r in rows if r['delta']>1e-12];losses=[r for r in rows if r['delta']< -1e-12];contrib=defaultdict(float)
for r in rows:contrib[r['audio_category']]+=r['delta']*100/152
report={'time':timestamp(),'samples':152,'wins':len(wins),'losses':len(losses),'ties':152-len(wins)-len(losses),'delta_points':sum(r['delta'] for r in rows)*100/152,'gain_audio_error_groups':dict(Counter(r['audio_category'] for r in wins)),'gain_remaining_gold_groups':dict(Counter(r['gold_category'] for r in wins)),'loss_gold_groups':dict(Counter(r['gold_category'] for r in losses)),'audio_category_net_contribution_points':dict(contrib),'state_fixed':sum(not r['audio_state'] and r['gold_state'] for r in rows),'state_regressed':sum(r['audio_state'] and not r['gold_state'] for r in rows),'input_sha256':{str(p):digest(p) for p in paths},'rows':rows,'scope':'Existing dev-A diagnostic reporting only; heuristic mutually exclusive error categories. No threshold, prompt or checkpoint selected. Gold also removes ASR time and changes history; not a pure ASR causal effect or reachable n-best gain.'}
p=Path('outputs/v11-r30-audio-gold-error-audit-01.json');assert not p.exists();atomic_json(p,report);print(json.dumps({k:v for k,v in report.items() if k not in ['rows','input_sha256','scope']}))
