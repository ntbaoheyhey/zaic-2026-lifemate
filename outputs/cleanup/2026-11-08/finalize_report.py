import collections
import csv
import datetime
import json
import pathlib
import subprocess

root = pathlib.Path.cwd()
out = root / 'outputs/cleanup/2026-11-08'
gib = 2**30
now = datetime.datetime.now().astimezone().isoformat()
assert int((out / 'unittest-final-full.exit').read_text()) == 0
assert 'Ran 1363 tests' in (out / 'unittest-final-full.log').read_text()
integrity = json.loads((out / 'integrity-after.json').read_text())
assert integrity['passed']
assert not (root / 'outputs/handoff/mac-model.lockdir').exists()
assert json.loads((root / 'outputs/handoff/disk-cleanup.json').read_text())['by'] == 'cleanup-v4'
before = int((out / 'before-df-k.txt').read_text().splitlines()[-1].split()[3]) * 1024
df = subprocess.check_output(['df', '-k', '/System/Volumes/Data'], text=True)
(out / 'after-df-k.txt').write_text(df)
(out / 'after.txt').write_text(subprocess.check_output(['df', '-h', '/System/Volumes/Data'], text=True))
after = int(df.splitlines()[-1].split()[3]) * 1024
actions = list(csv.DictReader((out / 'actions.tsv').open(), delimiter='\t'))
groups = {g: sum(int(x['bytes']) for x in actions if x['group'] == g) for g in 'ABCDEFGHIJK'}
local = sum(int(x['bytes']) for x in actions if x['group'] != 'I')
count = sum(int(x['files']) for x in actions if x['group'] != 'I')
top = sorted(actions, key=lambda x: int(x['bytes']), reverse=True)[:10]
docker_before = json.loads((out / 'docker-system-before.json').read_text())
docker_after = json.loads((out / 'docker-system-after.json').read_text())
layers = docker_before['LayersSize'] - docker_after['LayersSize']
decisions = json.loads((out / 'user-decisions.json').read_text())
jobs = [x for x in decisions if x['path'].startswith('outputs/kaggle/')]
outside = json.loads((out / 'outside-top15.json').read_text())
volume_sizes = {}
for line in (out / 'data-volume-du-k.txt').read_text().splitlines():
    pieces = line.split('\t', 1)
    if len(pieces) == 2:
        volume_sizes[pieces[1]] = int(pieces[0]) * 1024
for suffix, owner in [('Applications', 'Installed applications'), ('System/Library', 'macOS system data'), ('Library', 'Shared application support and developer tools'), ('opt/homebrew', 'Homebrew packages')]:
    path = '/System/Volumes/Data/' + suffix
    if not any(x['path'] == path for x in outside):
        outside.append({'path': path, 'bytes': volume_sizes[path], 'owner_inferred': owner, 'decision': 'MEASURE_ONLY'})
outside = sorted(outside, key=lambda x: x['bytes'], reverse=True)[:15]
(out / 'outside-top15.json').write_text(json.dumps(outside, indent=2) + '\n')

# Keep one final decision per exact path and clarify partial retired L2 removal.
rows = list(csv.DictReader((out / 'plan.tsv').open(), delimiter='\t'))
columns = list(rows[0])
latest = {row['path']: row for row in rows}
key = 'outputs/kaggle/v16-l2-visible-grounding-a152-01'
if key in latest:
    latest[key]['decision'] = 'XOÁ_MỘT_PHẦN'
    latest[key]['reason'] = 'Never launched and L2 closed; duplicate WAVs and fully reconstructable archive removed; all source, configuration and provenance retained.'
    latest[key]['evidence'] = 'V16-FINDINGS entries V16-L2-AUDIO-PREFLIGHT-01/V16-FULL-CHECKS-02; placeholder kernel owner; BOARD L2 CLOSED; final-actions-plan.json; final restore hash proofs.'
with (out / 'plan.tsv').open('w') as handle:
    writer = csv.DictWriter(handle, fieldnames=columns, delimiter='\t'); writer.writeheader(); writer.writerows(latest.values())

tar = json.loads((out / 'tar-after.json').read_text())
backup = json.loads((out / 'drive-upload.json').read_text())
statuses = json.loads((out / 'kaggle-status.json').read_text())
status_text = '; '.join(x['account'] + ' ' + x['job'] + ' ' + x.get('status', x.get('error', 'unknown')) + ' at ' + x.get('checked_at', 'unknown') for x in statuses)
labels = {'A': 'Old releases', 'B': 'Retired Kaggle archives', 'C': 'Models', 'D': 'Model research/conversion', 'E': 'Exact duplicate audio', 'F': 'Retired environments and project caches', 'G': 'Checkouts', 'H': 'External project caches', 'I': 'Docker image (logical size)', 'J': 'External project files', 'K': 'Retired unique experiment arrays backed up to Drive'}
lines = [
    '# ZAIC/LifeMate cleanup-v4 handoff — 2026-11-08',
    f'Completed {now}. Evidence directory: `outputs/cleanup/2026-11-08/`.',
    f'Data-volume free space: **{before/gib:.3f} → {after/gib:.3f} GiB**; observed net increase **{(after-before)/gib:.3f} GiB**. Concurrent system activity means this is not an exclusive attribution to cleanup.',
    f'Deleted **{count:,} local files / {local/gib:.3f} GiB logical**, plus one old LifeMate image and two stopped containers. Docker unique layers decreased by **{layers/gib:.3f} GiB**; do not add image logical size to actual df recovery.',
    'Read-only scan covered 4,708,481 files and 304 Git repositories across home, temporary roots, Applications, Library, opt and usr/local. 661 permission/read errors are preserved in scan-errors.json; Mail and Photos libraries were excluded from the file walk. No protected external content was modified.',
    'Final checks PASS: 1,363 full-data unittests, 23 unchanged skips; all 58,669 active files present; Git tracked/dirty/untracked bytes, status and HEADs unchanged; five BEST weight hashes unchanged; protected images intact; Kaggle CLI works.',
    'Test invocation correction: the final command initially used .venv, which lacks SciPy (four import errors, preserved in unittest-final.log). The documented .venv-full environment was then used; final evidence is unittest-final-full.log. No package installation or source change was needed.',
    f'Solution #1 remains local and unchanged: `outputs/release/pipeline-03/`; tar {tar["bytes"]:,} B, MD5 **{tar["md5"]}**. No solution upload or portal submission was performed.',
    f'Private backup of three retired experiment arrays: [{backup["file_id"]}]({backup["url"]}); 44,414,902 B, download/member SHA verification PASS, metadata rechecked. Original arrays removed; small audit ZIP retained. Sharing unchanged.',
    '',
    '| Group | Scope | Deleted logical GiB |',
    '|---|---|---:|',
]
lines += [f'| {g} | {labels[g]} | {groups[g]/gib:.4f} |' for g in 'ABCDEFGHIJK']
lines += [
    'All zero groups were investigated. HF whisper cache ownership was unproven; BEST and pinned models are active; no disposable clean checkout or proven external project payload was found.',
    '',
    '| Top 10 removed item/action | Logical GiB |',
    '|---|---:|',
]
lines += [f'| `{x["path"]}` | {int(x["bytes"])/gib:.4f} |' for x in top]
lines += [
    '',
    f'User decisions: **{len(jobs)} old staging directories / {sum(x["bytes"] for x in jobs)/gib:.3f} GiB** of proven duplicate WAVs remain because terminal collection/retirement is unverified; **59.629 GiB mixed Docker build cache**, **1.366 GiB shared pip** and **0.139 GiB shared uv** remain outside the allowed deletion scope. Per-item evidence and conditional commands: `outputs/cleanup/2026-11-08/user-decisions.tsv`.',
    'Docker cache is shared with CS201/Playwright: no global prune, volume deletion or unrelated image/container change. HF `mlx-community/whisper-large-v3-turbo` cache (1.503 GiB) is also retained because exact project ownership was not established.',
    'Checkouts removed: none. Main/train are protected; sub has an untracked .venv symlink. No unpublished commit or stash was discarded. Fetch, remote/worktree prune and default git gc completed; no safely removable branch. git-lfs is not installed, so no LFS prune was run.',
    'Retired paths that historical instructions may mention: old v16 Docker image, T018 environment binaries, removed Kaggle WAV copies and five staging archives, and three experiment NPZ arrays. All small metadata/source/predictions/traces remain.',
    'Restoration: start with `tombstones.jsonl` and per-path .DELETED.json. For old archive recipes, first restore any deleted staging dependency with `restore_deleted.py --path <directory>`; all 7,089 prior dependencies are covered. New archive recipes use protected originals directly and reproduce the exact compressed SHA-256.',
    'L2 A152 was never launched (placeholder owner; two explicit V16 findings) and BOARD is CLOSED; its archive/audio were removed after exact restoration checks. COMPLETE-but-uncollected or failed-status-query jobs were retained.',
    'Three Docker images protected: actual cleanup image a9dc, image.json reference ee8 and runtime 85fc. image.json references an older protected image; both retained intentionally. Old image source is preserved in docker-v16-source with restore_docker.py.',
    f'Active remote jobs preserved: {status_text}. acc5 and acc7/T053 untouched; no new job, model load, training, code change, commit or push.',
    'V17-NOW does not exist in this checkout; handoff delivered to `outputs/handoff/v17/INBOX-cleanup.md` without modifying another session state. Cleanup lock released after validation.',
    '',
    '| Outside project: measured only (initial allocated size; no deletion) | GiB | Inferred owner |',
    '|---|---:|---|',
]
lines += [f'| `{x["path"]}` | {x["bytes"]/gib:.3f} | {x["owner_inferred"]} |' for x in outside]
lines += [
    'Docker.raw is mixed project storage, measured separately (~121.678 GiB at scan), and excluded from this outside-only ranking; allocation need not shrink immediately after image removal. Docker Desktop → Settings → Resources → Disk usage can be reviewed by the user; Clean/Purge also removes retained images and is not recommended while Solution #1 depends on them.',
    'rclone is installed; its configured remote was not needed because the connected Drive backup had already been uploaded and fully verified. No unrelated remote or CloudStorage folder was modified.',
]
assert len(lines) <= 70, len(lines)
report = root / 'outputs/handoff/cleanup-2026-11-08.md'
report.write_text('\n'.join(lines) + '\n')
inbox = root / 'outputs/handoff/v17/INBOX-cleanup.md'
inbox.parent.mkdir(parents=True, exist_ok=True)
with inbox.open('a') as handle:
    handle.write(f'\n## Cleanup-v4 completed {now}\nSee `outputs/handoff/cleanup-2026-11-08.md`. Free disk {after/gib:.3f} GiB. Solution #1, BEST, active jobs, all provenance and Git work preserved. Restore retired staging only through recorded tombstones.\n')
summary = {'time': now, 'before_free_gib': before/gib, 'after_free_gib': after/gib, 'observed_net_free_increase_gib': (after-before)/gib, 'local_deleted_bytes': local, 'local_deleted_files': count, 'docker_unique_layers_removed_bytes': layers, 'groups': groups, 'actions': len(actions), 'tests': 1363, 'skipped': 23, 'integrity_passed': True, 'report_lines': len(lines)}
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
(out / 'NOW.md').write_text(f'# Cleanup-v4 complete\n- Completed {now}; report outputs/handoff/cleanup-2026-11-08.md.\n- Free disk {before/gib:.3f} → {after/gib:.3f} GiB; local removed {local/gib:.3f} GiB and one old Docker image.\n- Final full-data 1363 tests PASS,23 unchanged skips; integrity checks PASS.\n- Protected pipeline-03 tar MD5 {tar["md5"]}; BEST/source/status unchanged.\n- Private unique-array Drive backup verified; all restoration recipes in tombstones.\n- Active jobs: {status_text}.\n- Deferred decisions recorded in user-decisions.tsv; no remaining cleanup action within verified scope.\n- Cleanup lock released; no task processes left running.\n')
with (out / 'FINDINGS.jsonl').open('a') as handle:
    handle.write(json.dumps({'id': 'CLEANUP-V4-COMPLETE', 'time': now, 'claim': summary, 'evidence': ['actions.tsv', 'tombstones.jsonl', 'unittest-final-full.log', 'integrity-after.json', 'drive-verification.json', 'after-df-k.txt'], 'status': 'confirmed'}) + '\n')
ledger = root / 'outputs/cleanup/ledger.jsonl'
with ledger.open('a') as handle:
    handle.write(json.dumps({'time': now, 'session': 'cleanup-v4', 'freed_gib': (after-before)/gib, 'df_after_gib': after/gib, 'local_deleted_gib': local/gib, 'docker_unique_layer_decrease_gib': layers/gib, 'items': 'outputs/cleanup/2026-11-08/actions.tsv', 'measurement': 'df net change; concurrent system activity possible'}) + '\n')
state_path = root / 'outputs/handoff/disk-cleanup.json'
state = json.loads(state_path.read_text()); state.update(status='complete', completed_at=now, report='outputs/handoff/cleanup-2026-11-08.md')
state_path.write_text(json.dumps(state, indent=2) + '\n')
(root / 'outputs/handoff/disk-cleanup.lockdir').rmdir()
print(json.dumps(summary, indent=2))
