"""Retained-output analysis only; every output is quarantined."""
import hashlib,json,sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'scripts')
from c_empty_analysis import analyse,load_map
root=Path.cwd();out=root/'outputs/handoff/v22/C/analysis-public'
sample_path=Path('/Users/bao/Downloads/train+public_test/public_test/public_test.jsonl')
catalog_path=root/'outputs/handoff/v22/synth/pack-v1/tools/all_tools.json'
samples=load_map([sample_path]);cat=json.loads(catalog_path.read_text())
specs={t['name']:t for app in cat['apps'] for t in app['tools']}
config={
 'f5-wpm-e4':('outputs/public/v23-f5-seg1-alpha1-wpm-e4-public.jsonl',[f'outputs/kaggle/v22a-f5-fri-public-p{i}-01/collected/public.traces.jsonl' for i in range(2)]),
 'c2-wpl-all':('outputs/public/v23-c2-c1178-alpha1-wpl-all-public.jsonl',[f'outputs/kaggle/v23b-c1178-wpl-all-public-01/collected/p{i}/public.traces.jsonl' for i in range(2)])}
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'analysis_only':True,'no_reference_labels':True,'no_inference_or_prediction_changes':True,'models':{},'input_sha256':{}}
sets={}
for name,(pred,trace_paths) in config.items():
 paths=[root/p for p in trace_paths];details,summary=analyse(samples,load_map([root/pred]),load_map(paths),specs)
 report['models'][name]=summary;sets[name]={r['id'] for r in details if r['empty']}
 target=out/f'c11-extension-{name}-details.jsonl'
 assert not target.exists()
 target.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in details))
 for p in [sample_path,catalog_path,root/pred,*paths]:report['input_sha256'][str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['e4','e6']:
 rows=[json.loads(l) for l in (out/f'c11-{name}-details.jsonl').read_text().splitlines()];sets['c2-wpm-'+name]={r['id'] for r in rows if r['empty']}
report['pairwise_empty_overlap']={}
for i,(a,sa) in enumerate(sets.items()):
 for b,sb in list(sets.items())[i+1:]:
  report['pairwise_empty_overlap'][a+' vs '+b]={'both':len(sa&sb),'only_first':len(sa-sb),'only_second':len(sb-sa),'union':len(sa|sb)}
(out/'c11-extension-aggregate.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='input_sha256'},ensure_ascii=False))
