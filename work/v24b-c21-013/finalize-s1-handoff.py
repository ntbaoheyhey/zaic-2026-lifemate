"""Create an S1 review handoff only from complete, bound verification receipts."""
from pathlib import Path
import json
import shutil

from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v22_release_reproduction import verify
from v22_results import append_results


root = Path('outputs/release/v24-solution1-c21-013')
assert not (root / 's1-ready-receipt.json').exists(), 'Preserve the existing handoff'
image = load(root / 'image-receipt.json')
archive = load(root / 'archive-receipt.json')
smoke = load(root / 'cpu3-receipt.json')
runtime = load(root / 'final-runtime-validation.json')
parity = load(root / 'parity.json')
release = load(root / 'context/release.json')
release_sha = sha(root / 'context/release.json')
assert release['status'] == 'sealed'
for receipt in (image, archive, smoke, runtime):
    assert receipt['image_id'] == image['image_id']
    assert receipt['release_sha256'] == release_sha
assert archive['status'] == 'VERIFIED'
assert archive['gzip_test'] == archive['docker_load'] == 'PASS'
assert smoke['status'] == runtime['status'] == parity['status'] == 'PASS'
assert smoke['samples'] == 3 and smoke['network'] == 'none'
assert runtime['final_image'] and runtime['network'] == 'none'
assert parity['source_commit'] == release['source_commit']
assert parity['p50']['identical'] == 634 and not parity['p50']['differences']
assert parity['notebook']['predictions_identical'] == 317
verify(root / 'context', release)
tar = root / 'zac2026_lifemate_v24_s1.tar.gz'
assert Path(archive['archive']).resolve() == tar.resolve()
assert tar.stat().st_size == archive['bytes']
assert sha(tar) == archive['sha256']
checksums = (root / 'CHECKSUMS.txt').read_text()
assert archive['md5'] in checksums and archive['sha256'] in checksums
root_release = root / 'release.json'
if root_release.exists():
    assert sha(root_release) == release_sha
else:
    shutil.copyfile(root / 'context/release.json', root_release)
prefixes = len(parity['p30']['deadline_prefixes'])
text = Path('work/v24b-c21-013/SUBMIT-template.md').read_text()
text = text.replace(
    'Status: preparation template only. No v24 archive is ready for upload. Replace\n'
    'the pending values below from verified receipts after all required checks pass.',
    'Status: sealed and locally verified; awaiting C independent GO for this exact tar.\n'
    'Do not upload until that verdict identifies the checksum below.')
text = text.replace('Bytes / GiB: pending `archive-receipt.json`.',
                    f"Bytes / GiB: {archive['bytes']:,} / {archive['gib']:.3f}.")
text = text.replace('MD5 / SHA256: pending `archive-receipt.json` and `CHECKSUMS.txt`.',
                    f"MD5: `{archive['md5']}`. SHA256: `{archive['sha256']}`.")
text = text.replace('Image ID / release SHA256 / source commit: pending verified build and seal.',
                    f"Image ID: `{image['image_id']}`. Release SHA256: `{release_sha}`. "
                    f"Source commit: `{release['source_commit']}`.")
text = text.replace('Runtime CUDA version and sm_120 support must be\n  confirmed from the built image, not inferred from the base tag.',
                    f"Final image runtime: CUDA {runtime['observed']['cuda']}, "
                    f"PyTorch {runtime['observed']['torch']}; sm_120 is compiled. "
                    'This is a CPU import/metadata check, not an RTX 5090 execution measurement.')
start = text.index('## Evidence to populate before handoff')
end = text.index('## Re-run on an NVIDIA host')
text = text[:start] + '\n'.join([
    '## Measured evidence', '',
    'The reference research file scored **52.35** with a 50-second watchdog. '
    'A separately scored production 30-second Docker result has not been measured.', '',
    '- P50: **634/634** ordered tool-call and state-hash matches against the exact scored file.',
    f'- P30: **{parity["p30"]["identical"]}/634** identical; **{prefixes}** verified deadline prefixes; '
    'zero unexplained differences. Full per-sample evidence remains outside the image in parity.json.',
    '- Executed notebook: **317/317** ordered prediction matches. Both paths measure their own milliseconds.',
    '- P50 T4 timing: `' + json.dumps(parity['p50_t4_timing'], sort_keys=True) + '`.',
    '- P30 T4 timing: `' + json.dumps(parity['p30']['production_timing'], sort_keys=True) + '`.',
    '- **No RTX 5090 timing has been measured.**',
    '- Exact final-image CPU smoke: three real public samples, network none, original kit validation PASS; '
    f"{smoke['cpu_watchdog']}-second CPU-only watchdog under amd64 emulation. "
    'This does not establish production GPU latency.',
    '- Archive: gzip integrity PASS; docker load restored the same image ID; MD5 and SHA256 recorded.',
    '- Complete byte-pinned training source and the executed F5/WPL merge provenance are bound by release.json.',
    '', 'Production uses the split-supplied zaic_tools and one ToolEnv per sample, actual tool calls, '
    'a 30-second hard watchdog and a 27-second internal deadline. Both entrypoints emit the four required '
    'fields. Model loading is timed separately; each sample timer starts before audio is read.', '', '',
]) + text[end:]
text = text.replace('complete\ntraining reproduction material once the evidence above is verified.',
                    'complete\ntraining reproduction material bound by the verified release manifest.')
(root / 'SUBMIT.md').write_text(text)
record = {'time': now().isoformat(), 'status': 'SEALED_VERIFIED_AWAITING_C_GO',
          'archive': str(tar), 'bytes': archive['bytes'], 'gib': archive['gib'],
          'md5': archive['md5'], 'sha256': archive['sha256'],
          'image_id': image['image_id'], 'image_tag': image['image_tag'],
          'source_commit': release['source_commit'], 'release_sha256': release_sha,
          'p50_identical': 634, 'p30_deadline_prefixes': prefixes, 'notebook_identical': 317,
          'parity': str(root / 'parity.json'), 'parity_sha256': sha(root / 'parity.json'),
          'submit': str(root / 'SUBMIT.md'), 'submit_sha256': sha(root / 'SUBMIT.md'),
          'runtime_receipt': str(root / 'final-runtime-validation.json'),
          'cpu_smoke_receipt': str(root / 'cpu3-receipt.json'),
          'model_bytes': sum(sum(model['files_bytes'].values()) for model in release['models'].values()),
          'cpu_watchdog_command': smoke['command'], 'rtx5090_timing_measured': False,
          'request': 'C: independently inspect this exact tar and send S1 tar_verdict GO/NO-GO within60minutes. User uploads only after GO.'}
atomic_json(root / 's1-ready-receipt.json', record)
with locked(BUS / 'B2C.json'):
    bus = load(BUS / 'B2C.json')
    bus.update(updated=record['time'], s1_ready=record)
    atomic_json(BUS / 'B2C.json', bus)
append_results(BUS / 'RESULTS.jsonl', [{'session': 'B', 'time': record['time'],
    'model': 'F5-c1646 alpha1 + WPL all5036e4', 'checkpoint': 'F5-c1646',
    'metric': 's1_tar_sealed_verified', 'value': archive['sha256'], 'job': None,
    'receipt': str(root / 's1-ready-receipt.json'), 'independent_C_GO': False}])
atomic_json(BUS / 'v24B-B11.done', record)
with (root / 'STATE.md').open('a') as stream:
    stream.write('\nS1 handed to C '+record['time']+': '+str(tar)+', MD5 '+archive['md5']+
                 '. All B11 checks complete; user handoff waits for C independent GO.\n')
print(json.dumps(record), flush=True)
