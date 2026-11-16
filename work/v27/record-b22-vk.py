"""Close VK after independent fixed-layout B22 GO; reclaim only its rehearsal tar."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
bus = root / 'outputs/handoff/v22'
cpath = bus / 'C/v27C-B22-real-code.json'
c = json.loads(cpath.read_text())
assert c['verdict'] == 'GO' and c['under_three_hours']
assert all(c[k] == 'PASS' for k in ('K1', 'K2', 'K3_producer', 'K3_checker', 'gzip', 'independent_docker_load'))
assert c['uploadable'] is False and c['production_delivery_GO'] is False
s1b = root / 'outputs/release/v27-s1b/handoff.json'
assert s1b.exists()
s1c = json.loads((bus / 'C/v27C-S1b-final.json').read_text())
assert s1c.get('verdict', s1c.get('status')) == 'GO'
assert (root / 'outputs/release/v24-solution1-c21-013/portal-static-check-FAIL.json').exists()
archive = root / c['archive']
expected = root / 'outputs/release/v26-s2-pre/rehearsal/b22-real-code-s1-to-f4/b22-rehearsal-NOT-FOR-SUBMISSION.tar.gz'
assert archive == expected and not archive.is_symlink() and archive.stat().st_size == c['bytes']
with archive.open('rb') as stream:
    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
assert actual == c['sha256']
now = datetime.now().astimezone().isoformat()
done = bus / 'v27-VK.done'
assert not done.exists()
record = {'time': now, 'status': 'DONE', 'S1b_handoff': str(s1b.relative_to(root)),
          'S1b_md5': 'b9d29831b71845f6ec568ffef73aa5e5', 'S1b_C4': 'outputs/handoff/v22/C/v27C-S1b-final.json',
          'B22_checker': str(cpath.relative_to(root)), 'B22_checker_sha256': hashlib.sha256(cpath.read_bytes()).hexdigest(),
          'B22_total_wall_seconds': c['total_wall_seconds_rederived'], 'B22_real_code': True,
          'B22_K1_K2_K3_independent': 'PASS', 'portal_result': 'UNKNOWN',
          'old_V4_done_preserved': True, 'rehearsal_uploadable': False}
done.write_text(json.dumps(record, indent=2) + '\n')
state = root / 'outputs/release/v26-s2-pre/STATE.md'
with state.open('a') as out:
    out.write(f"\n{now}: V27 corrected real-/code B22 independent GO. Raw timestamp total{c['total_wall_seconds_rederived'] / 60:.6f}min includes disk and daemon interruptions; source1737/model16 pins independently rehashed; K1,K2,K3 producer+checker, gzip and independent same-image load PASS. Fresh download17.043612min; staging/build4.564594min; remaining recovery/archive phases included, not counted twice. Rehearsal only, no prediction parity or production qualification. S1b handoff and original-S1 FAIL verified; v27-VK.done written, historical v27-V4.done untouched.\n")
cleanup_path = root / 'work/v27/b22-rehearsal-tar-reclamation.json'
assert not cleanup_path.exists()
before = shutil.disk_usage(root).free / 2**30
archive.unlink()
cleanup = {'time': datetime.now().astimezone().isoformat(), 'authorization': 'codex-v27-single.md v27.5 V7',
           'deleted': c['archive'], 'bytes': c['bytes'], 'verified_sha256': actual,
           'checker': str(cpath.relative_to(root)), 'free_gib_before': before,
           'free_gib_after': shutil.disk_usage(root).free / 2**30,
           'sealed_archives_deleted': False, 'canonical_weights_deleted': False}
cleanup_path.write_text(json.dumps(cleanup, indent=2) + '\n')
assert cleanup['free_gib_after'] >= 95
with state.open('a') as out:
    out.write(cleanup['time'] + ': Removed only the checker-approved NOT-FOR-SUBMISSION rehearsal tar under v27.5 V7; fresh full SHA256 matched before removal. Evidence/context/image remain, S1/S1b/canonical weights untouched. Free disk' + str(round(cleanup['free_gib_after'], 3)) + 'GiB.\n')
print(json.dumps({'VK': 'DONE', 'B22_minutes': c['total_wall_seconds_rederived'] / 60, 'free_gib': cleanup['free_gib_after']}))
