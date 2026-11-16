"""Write/check the scheduled18:00 final binding; never run before that time."""
import argparse
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
bus=root/'outputs/handoff/v22'
croot=bus/'C'
context=root/'outputs/release/v27-g1d-c720/context-v279'
load=lambda p:json.loads(p.read_text())
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker',action='store_true')
args=parser.parse_args()
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
assert now>=datetime.fromisoformat('2026-11-16T18:00:00+07:00'),'Do not freeze early'
c4path=croot/'v27C-c720-final-v279.json'
c4=load(c4path)
assert c4['verdict']=='GO' and c4['stage']=='C4-c720' and c4['separate_checker']
assert c4['source_commit']=='f616445c4b17ac671406813d2f2d62c985e3b3f4'
release=load(context/'release.json')
config=load(context/'config/controller.json')
assert sha(context/'release.json')==c4['release_sha256']
assert release['source_commit']==c4['source_commit']
assert config['flags']=={'recover_empty_search':True,'date_table':True,'untranslated_fallback':False}
assert config['max_recovery_calls']==3
archive=root/c4['archive']
assert archive.is_file() and not archive.is_symlink() and archive.stat().st_size==c4['bytes']
binding={'candidate':'G1d-c720','initializer':'F5','alpha':1,
         'public_reference_score':58.33,'public_reference_sha256':c4['public_reference_sha256'],
         'source_commit':c4['source_commit'],'release_sha256':c4['release_sha256'],
         'model_files_sha256':{k:v['files_sha256'] for k,v in release['models'].items()},
         **{k:c4[k] for k in ('archive','bytes','md5','sha256','image_id')},
         'C4_sha256':sha(c4path)}
final_score=load(root/'outputs/public/v28-final/18-c720-final-parity.score.json')
score_check=load(croot/'v27C-file18-score-v28.json')
assert score_check['verdict']=='GO' and score_check['separate_checker']
assert final_score['public_score']==score_check['public_score']==58.33
assert sha(root/final_score['file'])==final_score['sha256']==score_check['sha256']
binding.update(final_public_file=final_score['file'],final_public_sha256=final_score['sha256'],
               final_public_score=final_score['public_score'],final_public_score_checker_sha256=sha(croot/'v27C-file18-score-v28.json'))
flags={'controller_commit':release['controller_commit'],'config':config,
       'config_sha256':sha(context/'config/controller.json'),
       'production_watchdog_seconds':release['watchdog_seconds'],'internal_seconds':release['internal_seconds'],
       'context_limit':release['context_limit']}
path=bus/'A2B.json'
backup=root/'work/v27/A2B-before-freeze-v28.json'
receipt=root/'work/v27/final-freeze-c720-v28.json'
if not args.checker:
    prior=load(path)
    assert not prior.get('final_llm') and not prior.get('final_flags')
    with backup.open('xb') as f:
        f.write(path.read_bytes())
    prior.update(final_llm=binding,final_flags=flags,final_selection_version='v28',
                 final_selection_at=now.isoformat(),updated_at=now.isoformat())
    temp=path.with_suffix('.v28-freeze-tmp')
    with temp.open('x') as f:
        json.dump(prior,f,indent=2)
        f.write('\n')
    os.replace(temp,path)
    record={'time':now.isoformat(),'verdict':'PRODUCED','A2B_sha256':sha(path),
            'backup_sha256':sha(backup),'C4_sha256':sha(c4path),'final_llm':binding,'final_flags':flags}
    with receipt.open('x') as f:
        json.dump(record,f,indent=2)
        f.write('\n')
else:
    current,old=load(path),load(backup)
    assert current['final_llm']==binding and current['final_flags']==flags
    assert datetime.fromisoformat(current['final_selection_at'])>=datetime.fromisoformat('2026-11-16T18:00:00+07:00')
    ignored={'final_llm','final_flags','final_selection_version','final_selection_at','updated_at'}
    assert {k:v for k,v in current.items() if k not in ignored}=={k:v for k,v in old.items() if k not in ignored}
    assert load(receipt)['A2B_sha256']==sha(path) and load(receipt)['backup_sha256']==sha(backup)
    for component,files in binding['model_files_sha256'].items():
        for name,pin in files.items():
            assert sha(context/'package/models'/component/name)==pin
    assert flags['controller_commit']=='453ae9f1f3cafd4485cefbbfa2f75db458786f77'
    record={'time':now.isoformat(),'verdict':'GO','separate_checker':True,
            'A2B_sha256':sha(path),'C4_sha256':sha(c4path),'model_files_rehashed':16,
            'unrelated_historical_keys_preserved':True,'archive':binding['archive'],'md5':binding['md5'],
            'final_llm':'G1d-c720','final_flags':flags}
    with (croot/'v27C-final-freeze-v28.json').open('x') as f:
        json.dump(record,f,indent=2)
        f.write('\n')
print(json.dumps({'verdict':record['verdict'],'final_llm':'G1d-c720','md5':binding['md5']}))
