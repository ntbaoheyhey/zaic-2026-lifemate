"""Report only filenames and detector counts from the quarantine source audit."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
p=root/'outputs/handoff/v22/C/analysis-public/v27-g1d-dossier-source-scan-r01.json'
d=json.loads(p.read_text())
print(json.dumps({k:d[k] for k in ('status','source_files_checked','strict_findings','unavailable_historical_corpus_paths','empty_corpus_paths')}))
for r in d['new_or_unreviewed_findings']:
    print(json.dumps({k:v for k,v in r.items() if k!='path'}|{'path':r['path']}))
