"""Record the checked final P50 file for handoff; never infer a submission/score."""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
bus=root/'outputs/handoff/v22'
checker=bus/'C/v27C-c720-final-public-v28.json'
review=json.loads(checker.read_text())
assert review['verdict']=='GO' and review['separate_checker']
assert review['public_score'] is None and not review['submitted'] and review['budget_debit']==0
path=root/review['file']
assert hashlib.sha256(path.read_bytes()).hexdigest()==review['sha256']
budget=bus/'PUBLIC-BUDGET.md'
old=budget.read_text()
match=re.search(r'Mon left (\d+) / 20',old.splitlines()[0])
assert match and int(match[1])>=5
assert review['file'] not in old,'Never replay the public handoff recorder'
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
why='Exact sealed-image P50 parity output;632/634 identical plus2 verified timeout prefixes; score unknown.'
row=f"| {now} READY | {review['file']} | {review['sha256']} | {why} | Await user submission/score; no debit |\n"
with budget.open('a') as f:
    f.write('\n## V28 final-image measurement\n\n'+row)
with (bus/'PUBLIC.md').open('a') as f:
    f.write(f"\n## [V28] Final-image P50 ready {now}\n\n{row}\n")
    f.write(f"634 states and {review['actual_calls_reexecuted']} actual calls reexecuted by producer and separate checker. "
            f"Image {review['image_id']}; sealed release {review['sealed_release_sha256']}. "
            "Timing4timeouts@50/66T4slow; explicit shipping exception already approved. "
            "58.33 is the earlier exact-stack reference score and is not assigned to this file. "
            "Monday balance unchanged; no upload or portal action performed.\n")
record={'time':now,'status':'READY_FOR_USER_PUBLIC_HANDOFF','file':review['file'],'sha256':review['sha256'],
        'reason':why,'checker_sha256':hashlib.sha256(checker.read_bytes()).hexdigest(),
        'public_score':None,'submitted':False,'budget_debit':0,'Monday_left':int(match[1])}
with (root/'work/v27/c720-public-handoff-v28.json').open('x') as f:
    json.dump(record,f,indent=2)
    f.write('\n')
print(json.dumps(record))
