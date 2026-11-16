"""Record/check the user's58.33000 report for the most recently handed file18."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
bus=root/'outputs/handoff/v22'
folder=root/'work/v27/file18-score-v28'
prediction=root/'outputs/public/v28-final/18-c720-final-parity.jsonl'
target=prediction.with_suffix('.score.json')
load=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
parser=argparse.ArgumentParser()
parser.add_argument('--checker',action='store_true')
args=parser.parse_args()
pin='1a0aa8af8ec6819fce663a5ccc0ad3e981d84a32008ed7702435ba0b71b44552'
assert sha(prediction)==pin
review=load(bus/'C/v27C-c720-final-public-v28.json')
assert review['verdict']=='GO' and review['separate_checker'] and review['sha256']==pin
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
if not args.checker:
    assert not target.exists()
    folder.mkdir()
    for name in ('PUBLIC.md','PUBLIC-BUDGET.md'):
        (folder/name).write_bytes((bus/name).read_bytes())
    old=(folder/'PUBLIC-BUDGET.md').read_text()
    assert old.splitlines()[0]=='Sun left 0 / 12 | Mon left 17 / 20'
    record={'time':now,'source':'User message immediately following file18 handoff',
            'exact_user_report':'58.33000','file':str(prediction.relative_to(root)),
            'sha256':pin,'public_score':58.33,'user_reported':True,
            'submission_timestamp':None,'submission_confirmed_by_score':True,
            'budget_day':'2026-11-16','budget_debit':1,'Monday_before':17,'Monday_after':16,
            'image_id':review['image_id'],'sealed_release_sha256':review['sealed_release_sha256'],
            'public_checker_sha256':sha(bus/'C/v27C-c720-final-public-v28.json'),
            'before_PUBLIC_sha256':sha(folder/'PUBLIC.md'),'before_budget_sha256':sha(folder/'PUBLIC-BUDGET.md')}
    with target.open('x') as f:
        json.dump(record,f,indent=2)
        f.write('\n')
    entry=(f"\n## [V28] File18 user score {now}\n\n"
           f"User reported58.33000 for {record['file']}, SHA256 {pin}. "
           "This exact final-image P50 parity file now has public58.33, equal to the earlier c720 reference. "
           "Submission timestamp unspecified. Monday17→16 charged once; Sunday0 unchanged. "
           "Production30-second output and private score remain unmeasured.\n")
    (bus/'PUBLIC-BUDGET.md').write_text(old.replace('Mon left 17 / 20','Mon left 16 / 20',1)+entry)
    with (bus/'PUBLIC.md').open('a') as f:
        f.write(entry)
    with (root/'research/lifemate/v28-final-summary.md').open('a') as f:
        f.write(entry)
    print(json.dumps({'status':'RECORDED','file':record['file'],'sha256':pin,'score':58.33,'Monday_left':16}))
else:
    record=load(target)
    assert record['exact_user_report']=='58.33000' and record['public_score']==58.33 and record['user_reported']
    assert record['sha256']==pin and record['file']==str(prediction.relative_to(root))
    assert record['submission_timestamp'] is None and record['budget_debit']==1
    assert (record['Monday_before'],record['Monday_after'])==(17,16)
    assert sha(folder/'PUBLIC.md')==record['before_PUBLIC_sha256']
    assert sha(folder/'PUBLIC-BUDGET.md')==record['before_budget_sha256']
    assert (bus/'PUBLIC-BUDGET.md').read_text().splitlines()[0]=='Sun left 0 / 12 | Mon left 16 / 20'
    for name in ('PUBLIC.md','PUBLIC-BUDGET.md'):
        text=(bus/name).read_text()
        assert text.count('## [V28] File18 user score ')==1
        section=text.split('## [V28] File18 user score ')[1]
        assert pin in section and '58.33000' in section and 'Monday17→16 charged once' in section
    receipt={'time':now,'verdict':'GO','separate_checker':True,'file':record['file'],'sha256':pin,
             'public_score':58.33,'score_receipt_sha256':sha(target),'Monday_left':16,
             'debit_exactly_once':True,'submission_timestamp':None,
             'public_checker_sha256':record['public_checker_sha256']}
    with (bus/'C/v27C-file18-score-v28.json').open('x') as f:
        json.dump(receipt,f,indent=2)
        f.write('\n')
    print(json.dumps(receipt))
