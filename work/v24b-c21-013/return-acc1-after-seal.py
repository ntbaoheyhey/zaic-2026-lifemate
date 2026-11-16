"""Return the borrowed account only after the exact S1 tar is locally verified."""

from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha

root = Path('outputs/release/v24-solution1-c21-013')
ready = load(root / 's1-ready-receipt.json')
archive = load(root / 'archive-receipt.json')
done = load(BUS / 'v24B-B11.done')
assert ready['status'] == 'SEALED_VERIFIED_AWAITING_C_GO'
assert archive['status'] == 'VERIFIED'
assert archive['gzip_test'] == archive['docker_load'] == 'PASS'
for key in ('sha256', 'md5', 'image_id', 'release_sha256', 'bytes'):
    assert ready[key] == archive[key] == done[key]
tar = root / 'zac2026_lifemate_v24_s1.tar.gz'
assert tar.stat().st_size == ready['bytes'] and sha(tar) == ready['sha256']
claims = load(Path('outputs/handoff/kaggle-claims.json'))['claims']
mine = [c for c in claims if c['account'] == 'acc1' and c['session'] == 'V24B']
assert mine and all(c['status'] in ('done', 'failed', 'cancelled') for c in mine)
assert all(c.get('collected_at') for c in mine)
stamp = now().isoformat()
with locked(BUS / 'B2A.json'):
    bus = load(BUS / 'B2A.json')
    releases = bus.setdefault('released_to_A', [])
    prior = [r for r in releases if r.get('account') == 'acc1']
    assert len(prior) <= 1
    if prior and prior[0].get('sealed_s1_sha256') == ready['sha256']:
        assert prior[0]['status'] == 'RETURNED_TO_A'
    else:
        record = {
            'account': 'acc1', 'status': 'RETURNED_TO_A', 'released_at': stamp,
            'reason': 'v26-B: S1 tar sealed and locally verified; all borrowed B jobs collected.',
            'sealed_s1_sha256': ready['sha256'], 's1_ready_receipt': str(root / 's1-ready-receipt.json'),
            'C_GO_required_only_for_user_handoff': True,
            'live_check_required_before_push': True,
            'quota_not_claimed': 'A must use fresh inventory/quota and shared claim admission.',
            'previous_B_release_records': prior,
        }
        bus['released_to_A'] = [r for r in releases if r.get('account') != 'acc1'] + [record]
        bus['s1_portal_test'].update(
            status='AWAITING_C_GO_AND_USER_TEST', archive_sha256=ready['sha256'],
            archive_md5=ready['md5'],
        )
        bus['updated_at'] = stamp
        atomic_json(BUS / 'B2A.json', bus)
print('acc1 returned after exact S1 seal; user delivery still requires C GO.')
