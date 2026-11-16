"""Compress completed C intermediates losslessly; retain trainer artifacts."""
import gzip,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from c_synth_delivery_guard import source_pins
before_pins=source_pins(c.SYNTH)
entries=json.loads((c.BASE/'C2A.json').read_text())['synth_batches']
pinned={str(c.ROOT/e[k]):c.sha(c.ROOT/e[k]) for e in entries for k in ('path','hold_path')}
paths=[]
for batch in ('c43','c44','c45','c46'):
 for name in ('source.jsonl','candidates.jsonl'):
  p=c.SYNTH/'staged'/batch/name
  if p.exists():paths.append(p)
 p=c.SYNTH/'accepted'/f'{batch}-sources.jsonl'
 if p.exists():paths.append(p)
for directory in ('c43-main','c43-r02','c44-main','c45-main','c46-main','c46-repaired','c46-stage-r01'):
 paths.extend((Path('work/c-synth')/directory).rglob('*.jsonl'))
records=[]
for p in paths:
 assert str(p) not in pinned
 assert not p.is_symlink()
 target=p.with_suffix(p.suffix+'.gz');assert not target.exists(),target
 payload=p.read_bytes();original=hashlib.sha256(payload).hexdigest()
 target.write_bytes(gzip.compress(payload,compresslevel=6,mtime=0))
 assert hashlib.sha256(gzip.decompress(target.read_bytes())).hexdigest()==original
 records.append({'original':str(p.relative_to(c.ROOT)) if p.is_absolute() else str(p),'sha256':original,'original_bytes':len(payload),'archive_bytes':target.stat().st_size,'archive_sha256':c.sha(target)})
 p.unlink()
assert before_pins==source_pins(c.SYNTH)
assert all(c.sha(Path(p))==sha for p,sha in pinned.items())
def size(p):return sum(f.stat().st_size for f in p.rglob('*') if f.is_file() and not f.is_symlink())
footprint=sum(size(p) if p.is_dir() else p.stat().st_size for p in c.SYNTH.iterdir() if p.name!='A-intake')+size(Path('work/c-synth'))
report={'time':c.now(),'archives':records,'saved_bytes':sum(r['original_bytes']-r['archive_bytes'] for r in records),'C13_owned_bytes':footprint,'source_logical_pins_unchanged':True,'trainer_and_hold_pins_unchanged':True,'restore':'Decompress .jsonl.gz to its original path; exact original SHA256 recorded. A-intake and every trainer/hold file remain untouched.'}
c.save(c.BASE/'C/c13-c46-intermediate-archival.json',report)
print(json.dumps({k:v for k,v in report.items() if k!='archives'}))
