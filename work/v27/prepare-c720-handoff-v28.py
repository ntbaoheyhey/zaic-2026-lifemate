"""Prepare final c720 documents only after actual C4 approval."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
build = root / 'outputs/release/v27-g1d-c720/final-build-v279'
bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
c4path = bus / 'C/v27C-c720-final-v279.json'
c4 = load(c4path)
assert c4['verdict'] == 'GO' and c4['stage'] == 'C4-c720' and c4['separate_checker']
assert (c4['P50_identical'], c4['P50_permitted_prefixes'], c4['P30_unexplained'], c4['notebook_identical']) == (632, 2, 0, 317)
assert c4['timing_exception_user_approved'] and (c4['timeouts_at_50s'], c4['T4_over_27_5s']) == (4, 66)
assert c4['public_score'] == 58.33
score_path = root / 'outputs/public/v28-final/18-c720-final-parity.score.json'
score_review_path = bus / 'C/v27C-file18-score-v28.json'
score, score_review = load(score_path), load(score_review_path)
assert score_review['verdict'] == 'GO' and score_review['separate_checker']
assert score_review['score_receipt_sha256'] == sha(score_path)
assert score['public_score'] == score_review['public_score'] == 58.33
assert sha(root / score['file']) == score['sha256'] == score_review['sha256']
for key in ('K1', 'K2', 'K3_producer', 'K3_checker', 'K4', 'K5_producer', 'K5_checker', 'K5b_producer', 'K5b_checker'):
    assert c4[key] == 'PASS', key
archive = root / c4['archive']
export = load(build / 'archive-receipt.json')
assert all(export[k] == c4[k] for k in ('archive','bytes','md5','sha256','image_id'))
assert archive.is_file() and not archive.is_symlink() and archive.stat().st_size == c4['bytes']
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
document = f'''# Final c720 submission — C4 approved

Ready at {now}; independent C4 GO at {c4['time']}. This is the final c720 tar.
Upload immediately; the18:00 A2B model-freeze record is a separate bookkeeping step.

## Exact archive

- File: `{c4['archive']}`
- Bytes: {c4['bytes']:,} ({c4['bytes']/2**30:.3f} GiB).
- MD5: `{c4['md5']}`
- SHA256: `{c4['sha256']}`
- Image ID: `{c4['image_id']}`
- Sealed release SHA256: `{c4['release_sha256']}`
- Frozen source: `{c4['source_commit']}`
- C4 receipt: `outputs/handoff/v22/C/v27C-c720-final-v279.json`.

## Upload and portal

Upload this unchanged tar to Google Drive, set Anyone with the link, then submit
the link and MD5 on the portal before16November2026 23:59 VN. Today's one Docker
solution test is reserved for this final image. The user uploads and submits.
Keep Kaggle reproduction resources private and share with Zalo AI Challenge2026.
Portal upload/test/result: not yet reported.

## What ships

G1d retained c720, F5 initializer, alpha1; frozen W-PL all5036 epoch4 ASR.
Controller453ae9f1f3cafd4485cefbbfa2f75db458786f77: recovery+date, cap3,
untranslated_fallback=false. Inference is offline, one ToolEnv per sample with
actual calls,30-second watchdog,27-second soft admission,28.5-second work cutoff
and1.5-second cleanup reserve; context at most16384. LLM below5B; conservative
total model elements {c4['conservative_parameters']:,}, below6B.
Model licences, release dates and full reproduction sources are pinned in the release.

## Exact evidence and measurement limits

- Reference public score58.33 belongs to `15-g1d-c720.jsonl`, SHA256 `{c4['public_reference_sha256']}`.
- P50:632/634 identical plus2 verified strict hard-timeout call prefixes. All prefix states were reexecuted.
- P30:{c4['P30_identical']} identical plus{c4['P30_verified_deadline_prefixes']} verified deadline prefixes;0 unexplained.
- Notebook:317/317 identical to CLI.
- Timing:4 timeouts@50;66 T4 samples above27.5seconds. Numeric timing gate FAILED; the user explicitly approved continuing c720 under v28 W1.6. Source unchanged.
- K1 real /code and linux/amd64 config:PASS. K2 streamed layer layout:PASS.
- K3 same exact MD5:producer PASS ({c4['K3_producer_seconds']}s), independent checker PASS ({c4['K3_checker_seconds']}s); actual docker load and config binding PASS.
- K4:real offline CPU3 smoke and independent ToolEnv replay PASS; VM restored.
- K5/K5b:producer and separate checker PASS on this exact sealed image; complete regular output and private-split priority verified.
- Archive source/model/content checks and C4:GO,0 unresolved content findings.
- Frozen-source validation:2199 tests,48 skips; Ruff PASS.

No RTX5090 execution or latency was measured. T4 timing is not RTX5090 timing.
CPU7200s emulation smoke proves functionality, not30-second performance.
The final-image P50 parity file18 now also has user-reported public58.33000,
independently bound to SHA256 {score['sha256']}; its score equals the earlier reference.
Production30-second output has no separate public score; private ranking is unknown.

## Known restart risk

Initial startup plus3 restarts is permitted. A fourth worker loss can exhaust the
cap and cause model_unavailable fallback lines. W2 audited8 P30 runs containing
2536 sample executions (repeated panels, not2536 unique examples):0 hard kills,
0 worker restarts,0 model_unavailable. The c720 subset contains634 executions.
This observed zero does not prove zero risk for future private input.

## NVIDIA-host command

```sh
docker load --input zac2026_lifemate_v27_c720.tar.gz
docker run --rm --platform linux/amd64 --gpus '\"device=0\"' --network none \\
  -v /absolute/path/to/test-root:/data:ro \\
  -v /absolute/path/to/result:/result \\
  {c4['image_id']} bash /code/predict.sh
```

Output:/result/submission.jsonl. Notebook:/code/predict_notebook.ipynb;
/code/start_jupyter.sh uses port9777 and token/password zac2026.
'''
target = build / 'SUBMIT.md'
with target.open('x') as f:
    f.write(document)
root_document = build.parent / 'SUBMIT.md'
with (root / 'work/v27/SUBMIT-before-handoff-v28.md').open('x') as f:
    f.write(root_document.read_text())
root_document.write_text(document)
summary = root / 'research/lifemate/v28-final-summary.md'
prior = summary.read_text()
backup = root / 'work/v27/final-summary-before-handoff-v28.md'
with backup.open('x') as f:
    f.write(prior)
remainder = prior[prior.index('## Why S3 failed'):]
remainder = remainder.replace('K1–K5/K5b,CPU3,K3twice,C4 remain PENDING.', 'K1–K5/K5b,CPU3,K3twice all PASS; actual archive C4 GO. See the exact archive fields and linked SUBMIT above.')
remainder = remainder.replace(
    'Sunday0/12 and Monday17/20 remain available as recorded.',
    'The historical pre-file18 balance was Sunday0/12 and Monday17/20. '
    'Current balance after the single file18 debit: Sunday0/12; Monday16/20 remaining.')
file18_row = '| 18 | final-image c720 P50 parity | same c720 checkpoint | same c720 checkpoint | User-reported58.33000; charged once; submission timestamp unspecified |'
file17_row = next(line for line in remainder.splitlines() if line.startswith('| 17 |'))
remainder = remainder.replace(file17_row, file17_row + '\n' + file18_row)
summary.write_text(f'''# LifeMate v28 — final summary

Final archive ready at {now}; C4 GO at {c4['time']}. Selected final: c720.
G1d retained c720, F5 initializer, alpha1; W-PL all5036epoch4; controller453ae9f1
recovery+date cap3; frozen source{c4['source_commit']}.
Earlier reference public58.33; exact final-image P50 file18 also scored58.33000,
SHA256 {score['sha256']}. Both are user-reported and separately bound.

Archive:`{c4['archive']}`; {c4['bytes']:,}bytes.
MD5:`{c4['md5']}`. SHA256:`{c4['sha256']}`.
Image:`{c4['image_id']}`. Release:`{c4['release_sha256']}`.
P50:632/634exact+2verified hard-timeout prefixes; P30:575exact+59verified deadline
prefixes/0unexplained; notebook317/317. Timing4timeouts@50/66T4slow: numeric gate
FAILED, explicit user exception approved. K1–K5/K5b,CPU3,K3twice PASS; C4 GO.
Full instructions:`outputs/release/v27-g1d-c720/final-build-v279/SUBMIT.md`.
User upload/test/portal result not reported. One Docker test today, final image only.
No RTX5090 timing was measured. Formal A2B model-freeze binding remains scheduled18:00.

''' + remainder)
stat = archive.stat()
receipt = {'time':now, 'status':'READY_FOR_USER_FINAL_C720_HANDOFF',
           **{k:c4[k] for k in ('archive','bytes','md5','sha256','image_id','release_sha256')},
           'archive_inode':stat.st_ino, 'archive_mtime_ns':stat.st_mtime_ns,
           'C4_sha256':sha(c4path), 'SUBMIT_sha256':sha(target), 'root_SUBMIT_sha256':sha(root_document), 'summary_sha256':sha(summary),
           'final_public_score':score['public_score'], 'final_public_sha256':score['sha256'],
           'final_public_score_checker_sha256':sha(score_review_path),
           'portal_submission':False, 'Drive_upload':False, 'formal_18h_freeze_recorded':False}
with (build / 'final-handoff-ready-v28.json').open('x') as f:
    json.dump(receipt,f,indent=2)
    f.write('\n')
print(json.dumps(receipt))
