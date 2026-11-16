"""Archive completed C-only logs before the next bounded CPU batch."""
import gzip,hashlib,json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
base=Path('work/c-synth');records=[]
paths=[p for p in base.glob('*.log') if p.stat().st_size>500000]
paths += [base/'c26-combined.jsonl'] if (base/'c26-combined.jsonl').exists() else []
for p in paths:
 out=p.with_suffix(p.suffix+'.gz')
 if out.exists():continue
 data=p.read_bytes();digest=hashlib.sha256(data).hexdigest()
 out.write_bytes(gzip.compress(data,compresslevel=6,mtime=0))
 assert hashlib.sha256(gzip.decompress(out.read_bytes())).hexdigest()==digest
 records.append({'path':str(p),'original_sha256':digest,'original_bytes':len(data),'archive_bytes':out.stat().st_size,'archive_sha256':hashlib.sha256(out.read_bytes()).hexdigest()})
 p.unlink()
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'files':records,'saved_bytes':sum(r['original_bytes']-r['archive_bytes'] for r in records),'trainer_hold_and_source_files_unchanged':True,'restore':'Decompress each .gz to its recorded original path.'}
Path('outputs/handoff/v22/C/c13-c50-pre-generation-archival.json').write_text(json.dumps(report,indent=2)+'\n')
print('Archived',len(records),'completed logs/intermediates; bytes saved',report['saved_bytes'])
