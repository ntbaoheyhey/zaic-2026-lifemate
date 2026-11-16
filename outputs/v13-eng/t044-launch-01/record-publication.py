"""Record tested source publication and prospective account scripts."""
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

root = Path('outputs/v13-eng/t044-launch-01')
bus = Path('outputs/handoff/v13')
now = datetime.now().astimezone().isoformat(timespec='seconds')
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def atomic(path, value):
    temporary = path.with_name(path.name + '.eng-tmp')
    temporary.write_text(value)
    os.replace(temporary, path)
publication = json.loads(Path('outputs/v13-eng/t044-cpu-03/publication.json').read_text())
assert publication['normal_push'] and publication['draft_pr7_head_body_verified']
files = ['quota.py', 'inventory.py', 'stage-publication.py', 'launch.py', 'push.py',
         'share-one.py', 'check-dataset.py', 'cleanup-upload.py', 'record-launch.py', 'record-terminal.py']
freeze = {'time': now, 'files': {name: sha(root / name) for name in files},
          'source_commit': publication['commit'], 'remote_action': False,
          'execution_gate': 'Exact ARCH execution_pins and launch_approved required before atomic claim or upload'}
(root / 'publication-scripts-freeze.json').open('x').write(json.dumps(freeze, indent=2) + '\n')
message = ('T044 sourcec0e83b8 normalpush and draftPR7 exacthead/body verified after1230full-data tests7skips/fullRuff. '
           'CPU03 acceptance acknowledged. Exact18filecollector877d1c72 and ten prospective publication/terminal scripts ready. '
           'Account, owner, fresh quota and idle status checks precede atomicclaim; both private resource types immediately receive ZAIC5572999 Editor with readback. '
           'No new remote resource or job. Awaiting exact execution review.')
(bus / '.lockdir').mkdir()
try:
    path = bus / 'INBOX-ARCH.md'
    atomic(path, path.read_text() + '\n## [new] ' + now + ' — T044 source publication\n' + message + '\nEvidence `outputs/v13-eng/t044-cpu-03/publication.json` and `outputs/v13-eng/t044-launch-01/publication-scripts-freeze.json`.\n')
    path = bus / 'INBOX-ENG.md'
    atomic(path, path.read_text().replace('## [new] 2026-11-06T15:40:49+07:00', '## [ack ' + now + '] 2026-11-06T15:40:49+07:00'))
    atomic(bus / 'heartbeat-ENG.json', json.dumps({'time': now, 'current_ticket': 'T044 exact execution review', 'next_check': 'ARCH collector review; then fresh authorized claim/private launch', 'state': 'active'}, indent=2) + '\n')
finally:
    (bus / '.lockdir').rmdir()
path = Path('research/lifemate/ENG-FINDINGS.jsonl')
number = max(int(json.loads(line)['id'].split('-')[-1]) for line in path.read_text().splitlines()) + 1
with path.open('a') as stream:
    stream.write(json.dumps({'id': f'ENG13-{number:03d}', 'time': now, 'claim': message, 'evidence': [str(root / 'publication-scripts-freeze.json'), 'outputs/v13-eng/t044-cpu-03/publication.json'], 'status': 'confirmed'}) + '\n')
path = Path('research/lifemate/ENG-NOW.md')
lines = path.read_text().splitlines()
lines[1] = '- Updated: ' + now + '; disk392GiB; T044CPU03 accepted; collector877d1c72 pending; sourcec0e83b8 published.'
lines[3] = '- Next: ARCH exact18filecollector review, then fresh atomic claim/private paired-fullmodel launch and ZAIC Editor readback.'
atomic(path, '\n'.join(lines) + '\n')
print(json.dumps({'finding': number, 'source': publication['commit'], 'remote_action': False}))
