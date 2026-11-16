"""Check current lane-A operational state without approving an image or archive."""
import hashlib
import json
import shutil
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
bus = repo / 'outputs/handoff/v22'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
authority = repo / 'research/lifemate/codex-v27-single.md'
assert hashlib.md5(authority.read_bytes()).hexdigest() == 'd39bdb954c184ad13b90953651b429c0'
image = load(repo / 'outputs/release/v26-s2-pre/final-build-v279/image.json')
sealed = repo / 'outputs/release/v26-s2-pre/context-v279/release.json'
evidence = {}
for suffix in ('seal-v279', 'final-output-contract-v279', 'static-v279'):
    path = bus / f'C/v27C-S2-{suffix}.json'
    receipt = load(path)
    assert receipt['verdict'] == 'GO' and receipt['separate_checker']
    assert receipt['release_sha256'] == sha(sealed) == image['release_sha256']
    assert receipt['source_commit'] == image['source_commit']
    if 'image_id' in receipt:
        assert receipt['image_id'] == image['image_id']
    evidence[str(path.relative_to(repo))] = sha(path)
for kind, expected in (('S2', 'GO'), ('S3', 'NO-GO')):
    path = bus / f'C/v27C-{kind}-full-parity-v278.json'
    receipt = load(path)
    assert receipt['verdict'] == expected and receipt['separate_checker']
    assert sha(repo / receipt['parity_report']) == receipt['parity_sha256']
    evidence[str(path.relative_to(repo))] = sha(path)
assert not load(bus / 'A2B.json').get('final_llm')
interface = load(bus / 'A2LB.json')
assert interface['candidate_request']['deadline'] == '2026-11-16T18:00:00+07:00'
assert interface['candidate_request']['scoring_ends'] == '2026-11-16T17:30:00+07:00'
assert interface['delivery']['prebuilt_by'] == '2026-11-16T18:30:00+07:00'
assert interface['delivery']['new_build_by'] == '2026-11-16T21:30:00+07:00'
assert interface['delivery']['hard_cutoff'] == '2026-11-16T22:00:00+07:00'
for name in ('A2B.json', 'A2LB.json'):
    statuses = load(bus / name)['shipping_qualification']
    assert statuses['S3']['verdict'] == 'NO-GO' and statuses['S2']['verdict'] == 'GO'
    assert statuses['S2']['image_id'] == image['image_id']
    assert not statuses['S2']['C4_GO'] and not statuses['S2']['uploadable']
    evidence[str((bus / name).relative_to(repo))] = sha(bus / name)
now_text = (bus / 'V27-NOW.md').read_text()
assert 'Final sealed-image K5/K5b pending' not in now_text
assert 'Selected P50p0 stays02/acc11 RUNNING' not in now_text
assert 'S2 final sealed-image K5/K5b producer/checker GO04:05' in now_text
readme = (repo / 'work/v27/README-v279-A-next.md').read_text().split('## S2 finishing order')[1].split('## Calendar')[0]
assert 'checker/s2-static-v279.py --execute' not in readme
assert 'checker/s2-cpu3-v279.py' in readme and 'do not launch it again' in readme
schedule_root = Path.home() / '.codex/automations'
schedules = [tomllib.loads(p.read_text()) for p in schedule_root.glob('lifemate*/automation.toml')]
ours = [s for s in schedules if s.get('target_thread_id') == '01a1dfb8-d4c7-7f11-8dfb-151eb12f7e5c' and s['status'] == 'ACTIVE']
assert len(ours) == 1 and ours[0]['id'] == 'lifemate-v27-m-t-phi-n-m-i-15-ph-t-2'
assert ours[0]['rrule'] == 'FREQ=MINUTELY;INTERVAL=15'
snapshot = load(repo / load(repo / 'work/v27/live-v279-A/latest.json')['summary'])
assert {r['account'] for r in snapshot} == set(load(bus / 'LANES.json')['lanes']['A']['accounts'])
assert all(r['complete'] and not r['jobs'] for r in snapshot)
cpu = load(repo / 'outputs/release/v26-s2-pre/final-build-v279/cpu3-run.json')
assert cpu['image_id'] == image['image_id']
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
          'verdict': 'GO', 'scope': 'Operational reporting and schedule only; no new image/archive/selection approval.',
          'separate_checker': True, 'authority_md5': hashlib.md5(authority.read_bytes()).hexdigest(),
          'evidence': evidence, 'cpu3_status': cpu['status'], 'owned_accounts_refreshed': len(snapshot),
          'one_active_current_chat_heartbeat': True, 'free_gib': shutil.disk_usage(repo).free / 2**30,
          'LB2A_present': (bus / 'LB2A.json').exists(), 'final_llm_selected': False,
          'image_approved': False, 'archive_approved': False}
target = bus / 'C/v27C-current-state-v279-0419.json'
with target.open('x') as stream:
    json.dump(record, stream, indent=2)
    stream.write('\n')
print(json.dumps(record))
