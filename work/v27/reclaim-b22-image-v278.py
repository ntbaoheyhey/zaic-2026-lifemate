"""Reclaim the authorized completed B22 rehearsal image; retain every source/tar."""
import hashlib
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
root = Path(__file__).resolve().parents[2]
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
review_path = root / 'outputs/handoff/v22/C/v27C-B22-real-code.json'
review = load(review_path)
assert review.get('verdict', review.get('status')) == 'GO'
assert (root / 'outputs/handoff/v22/v27-V4.done').exists()
context = root / 'outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4'
receipt = load(context / 'image.json')
tag = 'lifemate:v27-b22-real-code-f4-rehearsal'
assert receipt['image_tag'] == tag
image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', tag]))[0]
assert image['Id'] == receipt['image_id'] == 'sha256:587a72cb47e7ae4969c3a5336143b70fa817c929c9d9e09efb72d3b4645cdf03'
assert not subprocess.check_output(['docker', 'ps', '-aq', '--filter', 'ancestor=' + image['Id']]).strip()
protected = ['lifemate:v27-s3-vk2-staging-not-for-submission', 'lifemate:v27-s1b-real-code-f5c1646-wplall-e4',
             'lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix', 'lifemate-runtime:v21-qwen3-2507']
before = {name: json.loads(subprocess.check_output(['docker', 'image', 'inspect', name]))[0]['Id'] for name in protected}
free_before = shutil.disk_usage(root).free / 2**30
record = {'time': datetime.now().astimezone().isoformat(), 'session': 'V27', 'image_tag': tag,
    'image_id': image['Id'], 'image_bytes': image['Size'], 'action': 'delete completed rehearsal image and unused cache',
    'authority': 'codex-v27-single.md V4 permits rehearsal image deletion; source context and weights remain.',
    'checker_sha256': sha(review_path), 'recovery': str((context / 'context').relative_to(root)),
    'protected_images': before, 'archives_deleted': False, 'free_before_gib': free_before}
tombstone = context / 'image.DELETED.json'
assert not tombstone.exists()
tombstone.write_text(json.dumps(record, indent=2) + chr(10))
subprocess.run(['docker', 'image', 'rm', tag], check=True)
with (context / 'image-cache-reclamation-v278.log').open('x') as log:
    subprocess.run(['docker', 'builder', 'prune', '-f', '--keep-storage', '15GB'],
                   stdout=log, stderr=subprocess.STDOUT, check=True, timeout=600)
after = {name: json.loads(subprocess.check_output(['docker', 'image', 'inspect', name]))[0]['Id'] for name in protected}
assert before == after
record.update(status='RECLAIMED', df_after_gib=shutil.disk_usage(root).free / 2**30)
record['freed_gib'] = record['df_after_gib'] - free_before
tombstone.write_text(json.dumps(record, indent=2) + chr(10))
with (root / 'outputs/cleanup/ledger.jsonl').open('a') as f:
    f.write(json.dumps(record) + chr(10))
print(json.dumps({k: record[k] for k in ('status', 'image_tag', 'freed_gib', 'df_after_gib', 'archives_deleted')}))
