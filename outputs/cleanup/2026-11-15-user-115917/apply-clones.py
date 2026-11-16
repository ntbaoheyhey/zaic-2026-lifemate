"""Share APFS extents for verified inactive duplicates without removing paths."""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path.cwd().resolve()
RUN = ROOT / 'outputs/cleanup/2026-11-15-user-115917'
LOCK = ROOT / 'outputs/handoff/disk-cleanup.lockdir'

def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def signature(path):
    s = path.stat()
    return (s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino, s.st_nlink)

def expected(row):
    return (row['bytes'], row['mtime_ns'], row['ctime_ns'], row['inode'], row['nlink'])

def now():
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()

def append(path, record):
    with path.open('a') as f:
        f.write(json.dumps(record, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())

assert json.loads((LOCK/'owner.json').read_text())['by'] == 'user-request-cleanup'
assert not (ROOT/'outputs/handoff/mac-model.lockdir').exists()
assert 'Ran 2131 tests' in (RUN/'tests-before-corrected.log').read_text() and 'FAILED (errors=9, skipped=41)' in (RUN/'tests-before-corrected.log').read_text(), 'Completed baseline must be recorded before mutation'
assert not (RUN/'clone-actions.jsonl').exists(), 'Do not replay an applied plan'
plan = json.loads((RUN/'clone-ready.json').read_text())
sys.path.insert(0, str(ROOT/'scripts'))
from disk_guard import protected
safe = protected(ROOT) + [ROOT/'models', ROOT/'outputs/release', ROOT/'outputs/public', ROOT/'outputs/submissions', ROOT/'outputs/handoff/v22/A', ROOT/'outputs/handoff/v22/B', ROOT/'outputs/handoff/v22/C', ROOT/'outputs/handoff/v22/D']
tracked = set(subprocess.check_output(['git','ls-files','-z'], text=True).split('\0'))
assert not ({r['source'] for r in plan} & {r['target'] for r in plan})
opened = set()
for start in range(0, len(plan), 160):
    result = subprocess.run(['lsof','-nP','-Fpn','--',*[str(ROOT/r['target']) for r in plan[start:start+160]]], capture_output=True, text=True, timeout=40)
    assert result.returncode in (0,1) and not result.stderr.strip(), 'lsof could not establish unused files'
    opened.update(line[1:] for line in result.stdout.splitlines() if line.startswith('n'))
before = shutil.disk_usage(ROOT).free
records = []
skipped = []
source_hashes = {}
for row in plan:
    source, target = ROOT/row['source'], ROOT/row['target']
    why = None
    if row['target'] in tracked or str(target) in opened:
        why = 'tracked or currently open'
    elif any(target == p or p in target.parents for p in safe):
        why = 'protected by fresh state'
    elif target.is_symlink() or source.is_symlink() or any(p.is_symlink() for p in target.parents) or any(p.is_symlink() for p in source.parents):
        why = 'symlink path'
    elif signature(target) != expected(row['target_stat']) or signature(source) != expected(row['source_stat']):
        why = 'changed since inventory'
    if why:
        skipped.append({'path':row['target'],'reason':why})
        continue
    assert source.resolve().is_relative_to(ROOT) and target.resolve().is_relative_to(ROOT)
    assert target.stat().st_nlink == 1
    original = target.stat()
    assert stat.S_ISREG(original.st_mode)
    if source not in source_hashes:
        source_hashes[source] = sha256(source)
    assert source_hashes[source] == row['sha256'] == sha256(target), 'Both files must have identical bytes'
    names = subprocess.check_output(['/usr/bin/xattr',str(target)],text=True).splitlines()
    attributes = {name:''.join(subprocess.check_output(['/usr/bin/xattr','-px',name,str(target)],text=True).split()) for name in names}
    temporary = target.with_name('.'+target.name+'.cleanup-clone-'+str(os.getpid()))
    assert not temporary.exists()
    try:
        subprocess.run(['/bin/cp','-c','-p',str(source),str(temporary)],check=True,capture_output=True)
        shutil.copystat(target, temporary, follow_symlinks=False)
        for name in subprocess.check_output(['/usr/bin/xattr',str(temporary)],text=True).splitlines():
            if name not in attributes:
                subprocess.run(['/usr/bin/xattr','-d',name,str(temporary)],check=True,capture_output=True)
        for name,value in attributes.items():
            subprocess.run(['/usr/bin/xattr','-wx',name,value,str(temporary)],check=True,capture_output=True)
        os.chmod(temporary, stat.S_IMODE(original.st_mode))
        os.utime(temporary, ns=(original.st_atime_ns,original.st_mtime_ns))
        assert sha256(temporary) == row['sha256']
        assert signature(target) == expected(row['target_stat'])
        assert signature(source) == expected(row['source_stat'])
        record = {'path':row['target'],'source':row['source'],'bytes':row['bytes'],'sha256':row['sha256'],'time':now(),'method':'APFS copy-on-write clone','path_preserved':True,'content_preserved':True,'independent_future_writes':True,'restore':'Copy the retained source to this path and verify the recorded SHA256'}
        append(RUN/'clone-intent.jsonl',record)
        os.replace(temporary,target)
        assert not os.path.samefile(target,source)
        assert target.stat().st_mtime_ns == original.st_mtime_ns
        assert sha256(target) == row['sha256']
        append(RUN/'clone-actions.jsonl',record)
        records.append(record)
    finally:
        if temporary.exists():
            temporary.unlink()
after = shutil.disk_usage(ROOT).free
summary = {'time':now(),'status':'CLONED_WITH_PATHS_AND_BYTES_PRESERVED','files':len(records),'logical_duplicate_gib':sum(r['bytes'] for r in records)/2**30,'free_before_gib':before/2**30,'free_after_gib':after/2**30,'net_free_change_gib':(after-before)/2**30,'skipped':skipped}
(RUN/'clone-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
append(ROOT/'outputs/cleanup/ledger.jsonl',{'time':now(),'session':'user-request-cleanup','freed_gib':max(0,after-before)/2**30,'df_after_gib':after/2**30,'items':[{'action':'APFS clone deduplication','files':len(records),'logical_duplicate_gib':summary['logical_duplicate_gib']}],'evidence':str((RUN/'clone-actions.jsonl').relative_to(ROOT))})
print(json.dumps(summary,indent=2))
