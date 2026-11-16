"""Write the concrete fallback handoff only from the completed independent C4."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
bus = repo / 'outputs/handoff/v22'
out = repo / 'outputs/release/v26-s2-pre/final-build-v279'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
c4_path = bus / 'C/v27C-S2-final-v279.json'
c4 = load(c4_path)
assert c4['verdict'] == 'GO' and c4['separate_checker'] and not c4['final_llm_selected']
assert not load(bus / 'A2B.json').get('final_llm')
archive = repo / c4['archive']
export = load(out / 'archive-receipt.json')
assert all(export[k] == c4[k] for k in ('archive', 'bytes', 'md5', 'sha256', 'image_id'))
assert archive.is_file() and not archive.is_symlink() and archive.stat().st_size == c4['bytes']
for key in ('K1', 'K2', 'K3_producer', 'K3_checker', 'K4', 'K5_producer', 'K5_checker', 'K5b_producer', 'K5b_checker'):
    assert c4[key] == 'PASS'
assert c4['P50_identical'] == 634 and c4['P30_unexplained'] == 0 and c4['notebook_identical'] == 317
assert c4['public_score'] == 55.62 and c4['timeouts_at_50s'] == 0 and c4['T4_over_27_5s'] == 48
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
document = f'''# S2 fallback — independently approved exact archive

Ready at {now}. C4-S2 GO at {c4['time']}. This is the F4 + CN4 spare;
Monday final_llm selection remains at18:00 VN. The user uploads and submits.

## File and identity

- Archive: `{c4['archive']}`
- Size: {c4['bytes']:,} bytes ({c4['bytes']/2**30:.3f} GiB).
- MD5: `{c4['md5']}`
- SHA256: `{c4['sha256']}`
- Image ID: `{c4['image_id']}`
- Release SHA256: `{c4['release_sha256']}`
- Inference source: `{c4['source_commit']}`
- Independent C4: `outputs/handoff/v22/C/v27C-S2-final-v279.json`

## User handoff

You may upload this unchanged spare to Google Drive now with Anyone with the link.
Do not use Monday's single portal submission for this spare before the18:00 final
selection. The final tar target is18:30 if prebuilt, otherwise21:30, hard22:00.
S3 did not pass full parity/timing; this S2 archive passed its own complete gates.
Keep Kaggle reproduction resources private and share them with Zalo AI Challenge2026.
The portal provides no container logs; local final-image K5/K5b evidence is retained.

## Evidence

- K1 real /code,linux/amd64,empty entrypoint,CMD bash /code/predict.sh: PASS.
- K2 streaming layer layout: PASS98.4s.
- K3 exact tar: producer PASS{c4['K3_producer_seconds']}s and independent PASS{c4['K3_checker_seconds']}s; both bind the MD5 above.
- gzip and actual docker load: PASS;29 ordered layers and complete runtime config match the exact image.1747 source pins/16 model files match, with no extra or missing application payload.
- K4 CPU3:3/3 real samples,9 ToolEnv calls independently replayed; every observation/state hash matched, no timeout/execution error. Offline network,read-only data and restored VM verified.
- Final-image K5/K5b: producer and separate checker PASS. Actual train-derived ToolEnv hashes3/3; complete regular output and private split priority verified.
- P50:{c4['P50_identical']}/634 identical to scored reference. P30:{c4['P30_identical']} identical plus{c4['P30_verified_deadline_prefixes']} verified deadline prefixes,zero unexplained. Notebook:{c4['notebook_identical']}/317 identical.
- Timeouts@50:{c4['timeouts_at_50s']};T4 samples>27.5s:{c4['T4_over_27_5s']}. All840 archive content matches resolved without manual exceptions.
- Frozen source:2199 tests,48 skipped; Ruff PASS. Conservative total model parameters:{c4['conservative_parameters']:,},below6B;LLM below5B.

The first import checker stopped after successful K3/load because its raw-report
schema assumption was wrong. Its original script/log remain preserved. Exact
config blobs were then independently bound and15 adverse/actual checks passed;
one post-load continuation rehashed the tar and verified the existing successful
load. No image,source,model or archive bytes changed; load was not repeated.

## Stack and measured limits

F4-final alpha1 + W-PL all5036 epoch4; frozen controller453ae9f1 with
recover_empty_search=true,date_table=false,untranslated_fallback=false and
max_recovery_calls=3. Exact-stack P50 reference public score:{c4['public_score']}.
Production remains offline,one ToolEnv per sample,actual calls,30s watchdog,
27s internal deadline and context at most16384. Source/model provenance and
licences are pinned in release.json and the included reproduction dossier.
No RTX5090 run or latency measurement exists. CPU7200s smoke proves execution,
not production30s timing. The production30s output has no separate public score.

## NVIDIA-host invocation

```sh
docker load --input zac2026_lifemate_v27_s2pre.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \\
  -v /absolute/path/to/test-root:/data:ro \\
  -v /absolute/path/to/result:/result \\
  {c4['image_id']} bash /code/predict.sh
```

Output:/result/submission.jsonl. Notebook:/code/predict_notebook.ipynb;
/code/start_jupyter.sh uses port9777 and token/password zac2026.
'''
target = out / 'SUBMIT.md'
with target.open('x') as stream:
    stream.write(document)
stat = archive.stat()
receipt = {'time': now, 'status': 'READY_FOR_USER_FALLBACK_HANDOFF', 'scope': 'S2 fallback; not final_llm selection',
           **{k: c4[k] for k in ('archive', 'bytes', 'md5', 'sha256', 'image_id', 'release_sha256')},
           'archive_inode': stat.st_ino, 'archive_mtime_ns': stat.st_mtime_ns,
           'C4': str(c4_path.relative_to(repo)), 'C4_sha256': sha(c4_path),
           'SUBMIT': str(target.relative_to(repo)), 'SUBMIT_sha256': sha(target),
           'final_llm_selected': False, 'portal_submission': False, 'Drive_upload': False}
with (out / 'fallback-handoff-ready-v279.json').open('x') as stream:
    json.dump(receipt, stream, indent=2)
    stream.write('\n')
print(json.dumps(receipt))
