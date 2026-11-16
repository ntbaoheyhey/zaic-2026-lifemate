"""Create K5 private-shaped fixtures from three official train rows only."""
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'.worktrees/ship/src'))
from lifemate.asr import audio_references

train=Path.home()/'Downloads/train+public_test/train'
dest=root/'work/v27/k5-private-mini'
assert not dest.exists()
rows=[json.loads(s) for s in (train/'train.jsonl').read_text().splitlines() if s.strip()][:3]
folder=dest/'private_test'
folder.mkdir(parents=True)
shutil.copytree(train/'zaic_tools',folder/'zaic_tools',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
shutil.copy2(train/'train_tools_catalog.json',folder/'private_test_tools_catalog.json')
environment=folder/'private_test_environment'
environment.mkdir()
visible=[]
for row in rows:
    sid=row['id']
    source=train/'train_environment'/sid
    if source.is_dir():
        shutil.copytree(source,environment/sid)
    else:
        source=train/'train_environment'/(sid+'.json')
        assert source.is_file(), 'Inspect train environment filename convention'
        shutil.copy2(source,environment/source.name)
    item={k:copy.deepcopy(row[k]) for k in ('id','context','history','audio') if k in row}
    for turn in item.get('history',[]):
        if turn.get('role')=='user':
            turn.pop('text',None)
            turn.pop('audio_text',None)
    for name in audio_references(item):
        source=(train/name).resolve()
        assert source.is_relative_to(train) and source.is_file()
        target=folder/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
    visible.append(item)
visible[0]['extra_portal_field']='ignored-by-production-fixture'
(folder/'private_test.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in visible))
receipt={'time':datetime.now().astimezone().isoformat(),'samples':len(visible),'source_split':'train',
    'train_manifest_sha256':hashlib.sha256((train/'train.jsonl').read_bytes()).hexdigest(),
    'fixture_manifest_sha256':hashlib.sha256((folder/'private_test.jsonl').read_bytes()).hexdigest(),
    'extra_unknown_field':True,'public_or_private_data_read':False,'root':str(dest.relative_to(root))}
(dest/'fixture.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
