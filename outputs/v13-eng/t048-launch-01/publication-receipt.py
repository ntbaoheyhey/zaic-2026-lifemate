"""Verify published source pins and preserve the draft pull-request receipt."""
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

root = Path('outputs/v13-eng/t048-launch-01')
cpu = Path('outputs/v13-eng/t048-cpu-02')
freeze = json.loads((cpu / 'freeze.json').read_text())
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
remote = subprocess.check_output(['git', 'rev-parse', 'origin/codex/lifemate-autopilot'], text=True).strip()
assert head == remote
for name, digest in freeze['source_pins'].items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == digest
    assert hashlib.sha256(subprocess.check_output(['git', 'show', head + ':' + name])).hexdigest() == digest
pr = json.loads(subprocess.check_output(['gh', 'pr', 'view', '7', '--json', 'headRefOid,headRefName,isDraft,state,body'], text=True))
assert pr['headRefOid'] == head and pr['headRefName'] == 'codex/lifemate-autopilot'
assert pr['isDraft'] and pr['state'] == 'OPEN'
body = pr['body']
assert '## T048 generated runtime integration' not in body
body += '''\n\n## T048 generated runtime integration\n\nARCH independently accepted the CPU02 package after 82 tests, four actual notebook layouts and four fresh child processes. Cold construction records four compilations and five loads. Warm construction records zero compilations and five loads. A failed first utility load retains its valid creation, allowing the strict child to reuse it while preserving the first failure classification. The package passes 1,281 full-data tests with seven skips and repository Ruff. All 16 original numerical-core members and the five accepted policy/load functions retain their identity. Native compiler, loader, exports and GPU edges in these CPU fixtures remain artificial.\n\nThe frozen 29-file terminal collector preserves both raw journals, construction ledgers, same-pair transfer hashes, native mapping census, original numerical comparisons, actual A0 and startup evidence. Fifteen integration tests pass with explicit fixture injections and Linux-device projections. The requested-mapping lexical-path gap found by ARCH now has a finite correction and regression. Exact collector and GPU launch review remain pending. BEST remains 30.557644 on Kaggle dev-A audio.\n'''
(root / 'pr7-cpu-body.md').write_text(body)
subprocess.run(['gh', 'pr', 'edit', '7', '--body-file', str(root / 'pr7-cpu-body.md')], check=True)
after = json.loads(subprocess.check_output(['gh', 'pr', 'view', '7', '--json', 'headRefOid,headRefName,isDraft,state,body'], text=True))
assert after['headRefOid'] == head and after['isDraft'] and after['state'] == 'OPEN' and after['body'] == body
(root / 'pr7-cpu-verified.json').write_text(json.dumps(after, indent=2) + '\n')
receipt = {'time': datetime.now().astimezone().isoformat(timespec='seconds'), 'commit': head, 'normal_push': True, 'draft_pr7_head_body_verified': True, 'full_unittest': 1281, 'skipped': 7, 'ruff': True, 'source_pins': freeze['source_pins']}
with (cpu / 'publication.json').open('x') as stream:
    json.dump(receipt, stream, indent=2)
    stream.write('\n')
print(json.dumps({'commit': head, 'pins': len(freeze['source_pins']), 'draft_pr_verified': True}))
