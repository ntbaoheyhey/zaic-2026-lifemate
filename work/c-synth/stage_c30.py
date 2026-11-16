import json,subprocess,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
parts=[Path(f'work/c-synth/c30-{name}/sources.jsonl') for name in ('pilot','main')]
rows=[r for p in parts for r in c.load_rows(p)]
assert len(rows)==1200 and len({r['id'] for r in rows})==1200
out=Path('work/c-synth/c30-combined.jsonl');assert not out.exists();c.write_rows(out,rows)
new=[r for r in rows if r['meta'].get('secondary_clarification')]
cells=Counter((r['meta']['app'],r['meta']['secondary_clarification']['slot'],r['meta']['secondary_clarification']['resolved']) for r in new)
assert len(cells)==6,cells
report={'time':c.now(),'source':'C','rows':len(rows),'sha256':c.sha(out),'parts':{str(p):c.sha(p) for p in parts},'per_family':dict(Counter(r['meta']['family'] for r in rows)),'secondary_clarification_sources':len(new),'secondary_cells':{f'{a}/{s}/resolved={v}':n for (a,s,v),n in cells.items()}}
c.save(out.with_suffix('.json'),report)
p=c.BASE/'C/c13-c30-plan.json';d=json.loads(p.read_text());d.update(status='STAGING1200',input=str(out),input_sha256=c.sha(out),secondary_cells=report['secondary_cells'],time=c.now());c.save(p,d)
subprocess.run([sys.executable,'scripts/c_synth_intake.py','stage','--batch','c30','--input',str(out),'--sha256',c.sha(out),'--jobs','2'],check=True)
