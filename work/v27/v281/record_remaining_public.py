"""Record one checked measurement handoff without inferring submissions or scores."""
import json
import re
from common import ROOT, HERE, load, sha, now, write

review_path = ROOT / 'outputs/handoff/v22/C/v27C-v281-remaining-public.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['separate_checker']
assert len(review['files']) == 8 and review['budget_debit'] == 0
assert all(f['public_score'] is None and not f['submitted'] for f in review['files'])
receipt = HERE / 'remaining-public-handoff.json'
assert not receipt.exists()
marker = '## V281-REMAINING-USER-REQUEST-20261116'
budget = ROOT / 'outputs/handoff/v22/PUBLIC-BUDGET.md'
old_header = budget.read_text().splitlines()[0]
balance = re.search(r'Mon left (\d+) / 20', old_header)
assert balance and int(balance[1]) >= 12
lines = [marker, '', 'User explicitly requested all remaining files to try. Eight complete634 measurements; no upload, score or slot debit inferred.',
         'The selected c720 Docker archive is unchanged. Late/near-duplicate measurement handoff does not override any parity/image failure.',
         '', '| File | SHA256 | Purpose and limitations | Score / submission |', '|---|---|---|---|']
for item in review['files']:
    assert sha(ROOT / item['file']) == item['sha256']
    lines.append(f"| {item['file']} | {item['sha256']} | {item['note']} | Unreported; no debit |")
lines += ['', f"Independent checker: {review_path.relative_to(ROOT)}. Bundle: {review['bundle']}. All5072states/11747actual calls replayed.",
          'Public-score replies for files13/22-28 are distinct from the final Docker portal test. Charge a slot only once on actual user confirmation.']
for path in (budget, ROOT / 'outputs/handoff/v22/PUBLIC.md'):
    assert marker not in path.read_text()
    with path.open('a') as stream:
        stream.write('\n\n' + '\n'.join(lines) + '\n')
assert budget.read_text().splitlines()[0] == old_header
write(receipt, {'time': now().isoformat(), 'status': 'READY_FOR_USER_HANDOFF',
                'checker_sha256': sha(review_path), 'files': review['files'],
                'bundle': review['bundle'], 'bundle_sha256': review['bundle_sha256'],
                'budget_debit': 0, 'Monday_left': int(balance[1]), 'submitted': False})
print(json.dumps({'files': 8, 'Monday_left': int(balance[1]), 'budget_debit': 0}))
