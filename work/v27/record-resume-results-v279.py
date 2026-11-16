"""Record only independently checked lane-A work and current owned observations."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
receipts = {key: bus / 'C' / name for key, name in {
    's2_context': 'v27C-S2-context-v279.json', 'config': 'v27C-config-schema-v279.json',
    's3_p30': 'v27C-v27b-s3-p30-p0-02.json', 's2_p30_0': 'v27C-v27b-s2pre-p30-p0-01.json',
    's2_p30_1': 'v27C-v27b-s2pre-p30-p1-01.json',
    's2_retry': 'v27C-S2-notebook-retry-launch-v279.json',
    's3_rescue': 'v27C-S3-rescue-launches-v279.json',
    'operations': 'v27C-selected-operations-v279.json',
}.items()}
records = {key: load(path) for key, path in receipts.items()}
assert all(record['verdict'] == 'GO' and record['separate_checker'] for record in records.values())
assert all(records[key]['samples'] == 317 for key in ('s3_p30', 's2_p30_0', 's2_p30_1'))
assert records['s2_context']['release_sha256'] == sha(repo / 'outputs/release/v26-s2-pre/context-v279/release.json')
assert len(records['s3_rescue']['jobs']) == 3
assert not (bus / 'v27-VK2.done').exists()
snapshot = load(repo / load(repo / 'work/v27/live-v279-A/latest.json')['summary'])
assert all(row['complete'] for row in snapshot)
lines = (bus / 'V27-NOW.md').read_text().splitlines()
lines[0] = stamp.isoformat() + ' v27.9 ACTIVE: lane A ship lane; model freeze Mon 18:00, final tar 18:30-21:30; lane B owns public'
candidate = load(bus / 'LB2A.json') if (bus / 'LB2A.json').exists() else None
candidate_note = ('LB2A present: independently verify the candidate/export binding before a rolling build.' if candidate else
                  'LB2A absent at' + stamp.strftime('%H:%M') + '; retain scored S3 default until a checked replacement qualifies.')
replace = {
    'LANES ownership verified;': 'LANES ownership verified; only A accounts below. ' + candidate_note,
    'S3 corrected-source attempt02': 'S3 selected jobs: attempt02 P50p1/P30p0 checked GO; attempt03 rescues P50p0/acc4,P30p1/acc12,notebook/acc4 submitted and launch-checker GO. Original queued attempt02 jobs remain diagnostic; no cancellation.',
    'S2-pre qualification:': 'S2-pre: both P30 shards collected/checker GO (634 rows; max27.360s/27.124s; no over30s). P50p0/acc3 and P50p1/acc19 queued. Notebook01 ERROR after271 rows/cap5400s; checked notebook02 submitted23:25 onacc14 cap10800s/6GPUh, observed RUNNING.',
    'S3 checked raw progress:': 'S3 checked raw progress:2/5 selected jobs GO. P50p1 is317/317 exact,1 timeout50,11 slowT4; P30p0 has317 rows,max27.278s,zero over30. Full P50/P30/notebook parity absent; no seal/image/tar approval.',
}
for index, line in enumerate(lines):
    for prefix, value in replace.items():
        if line.startswith(prefix):
            lines[index] = value
            break
    if line.startswith('| acc11 |') and '| 0 |' in line:
        columns = line.split('|')
        columns[-2] = ' Next: diagnose queued S2 P50 and preregister an alternate attempt only with evidence; reserve quota6GPUh+1h '
        lines[index] = '|'.join(columns)
    if line.startswith('| acc7 |') and '| 0 |' in line:
        columns = line.split('|')
        columns[-2] = ' Short checked export reserve; quota below every remaining full-parity cap plus1h '
        lines[index] = '|'.join(columns)
notes = [
    'S2 context-v279 independent GO:1745 pinned sources including1262 F4 dossier files,12 stages/4 receipt aliases,16 model files rehashed; manifest7c21faf4e3da45312cfd4a61f49e92e54a06a90cdbcf1c5bfcb70211d4c3b46e; still qualification-only.',
    'Config checker repair: actual flags are nested; S2 checker succeeded on one retry. S3 static/final checkers corrected;3 actual-policy/12 rejection checks and2 missing-evidence guards PASS. No inference/source/model change.',
    'Queue diagnosis: complete acc2 inventory96 entries found only its owned P50p0 QUEUED with no start after>2h; provider cause unknown. Three fixed rescue selections were preregistered before outputs; original late outputs stay diagnostic.',
    'New commands: collect-qualification-v279.py JOB -> wait exit -> checker/qualification-v279r.py JOB; aggregate-qualification-v279r.py S3/S2 then --checker; final C4 uses checker/s3-final-v279r.py. Exact instructions in README-v279-A-next.md.',
    'Sun23:30 milestone MISSED: final S3 build not started because full raw parity absent. User notified. Mon04:00 seal/06:00 fallback hand remain targets, subject to real qualification/C4.',
    'Claim-lock recovery: S2 P30p0 raw download complete; collector close timed out against owned inventory scan. Saved collection/checker GO synchronized once under helper; no redownload/push replay. Never overlap claim mutations.',
    'S3 rescue launch admission: full private inventories and exact input access checked; each job6GPUh,1h reserve; second acc4 session reserved the first full6GPUh as well. Saved push receipts are final, do not rerun launch wrappers.',
]
at = next(index for index, line in enumerate(lines) if line.startswith('| Account'))
lines[at:at] = notes
(bus / 'V27-NOW.md').write_text('\n'.join(lines) + '\n')
path = repo / 'work/v27' / ('resume-results-' + stamp.strftime('%Y%m%dT%H%M%S') + '.json')
report = {'time': stamp.isoformat(), 'status': 'PROGRESS_RECORDED_NO_IMAGE_APPROVAL',
          'receipts': {key: {'path': str(value.relative_to(repo)), 'sha256': sha(value)} for key, value in receipts.items()},
          'disk_free_gib': shutil.disk_usage(repo).free / 2**30, 'source_changed': False,
          'S3_selected_jobs_checked': 2, 'S3_rescue_pushes_checked': 3, 'S2_P30_rows_checked': 634,
          'model_freeze': '2026-11-16T18:00:00+07:00', 'ship_approved': False}
with path.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'status': report['status'], 'receipt': str(path.relative_to(repo)), 'disk_free_gib': report['disk_free_gib']}))
