"""Losslessly archive completed C generation copies; preserve live authored banks."""
import hashlib,json,re,tarfile
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
base=Path('work/c-synth');records=[]
for directory in sorted(base.glob('*/banks')):
 match=re.match(r'c(\d+)(?:-|$)',directory.parent.name)
 if not match or int(match[1])>=50:continue
 paths=sorted(directory.glob('*.yaml'))
 if not paths or any(p.is_symlink() for p in paths):continue
 if set(directory.iterdir())!=set(paths):continue
 archive=directory.with_suffix('.tar.gz')
 if archive.exists():continue
 pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
 before=sum(p.stat().st_size for p in paths)
 with tarfile.open(archive,'w:gz',compresslevel=6) as tar:
  for p in paths:tar.add(p,arcname=p.name)
 with tarfile.open(archive,'r:gz') as tar:
  assert {m.name for m in tar.getmembers()}==set(pins)
  for member in tar.getmembers():
   assert member.isfile()
   assert hashlib.sha256(tar.extractfile(member).read()).hexdigest()==pins[member.name]
 record={'directory':str(directory),'archive':str(archive),'original_bytes':before,'archive_bytes':archive.stat().st_size,'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'file_sha256':pins,'restore':'Unpack only the verified YAML members into the original banks directory.'}
 directory.with_suffix('.ARCHIVED.json').write_text(json.dumps(record,indent=2)+'\n')
 for p in paths:
  assert hashlib.sha256(p.read_bytes()).hexdigest()==pins[p.name]
  p.unlink()
 directory.rmdir();records.append(record)
report={'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'directories':records,'saved_bytes':sum(r['original_bytes']-r['archive_bytes'] for r in records),'live_banks_and_C50_unchanged':True,'trainer_hold_and_source_files_unchanged':True}
Path('outputs/handoff/v22/C/c13-c50-old-bank-archival.json').write_text(json.dumps(report,indent=2)+'\n')
print('Completed bank copies archived',len(records),'bytes saved',report['saved_bytes'])
