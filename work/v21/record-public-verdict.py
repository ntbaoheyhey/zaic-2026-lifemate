"""Record one retained full public verdict and expose only S2-qualified bytes."""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

family, alpha = sys.argv[1:]
assert family in {'r1', 'c2', 'c2-c480', 'c2-c720', 'c2-c960'} and alpha in {'100', '070'}
tag = '' if alpha == '100' else '-a070'
job = f'v21-{family}{tag}-public-01'
directory = Path('outputs/submissions') / job
report = json.loads((directory / 'validation.json').read_text())
official_path = Path('work/v21') / f'{family}{tag}-official-schema-check.json'
official = json.loads(official_path.read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert report['samples'] == official['samples'] == 634
assert official['predictions_sha256'] == sha(directory / 'predictions.jsonl')
assert official['traces_sha256'] == sha(directory / 'predictions.traces.jsonl')
assert official['format']['status'] == 'PASS'
assert official['journal']['unknown_state_hashes'] == 0
assert official['trace_schema_disagreements'] == 0
results_path = Path('outputs/handoff/v20/RESULTS.jsonl')
results = [json.loads(s) for s in results_path.read_text().splitlines()]
assert not any(r.get('run_id') == job for r in results), 'Retain the existing verdict'
ready = report['status'] == 'READY_FOR_USER_UPLOAD'
assert ready == (report['s2_gate']['passed'] and report['overall']['execution_errors'] == 0)
now = datetime.now().astimezone().isoformat()
public = None
if ready:
    assert sum(r.get('time', '').startswith(now[:10]) and r.get('status') == 'PUBLIC_READY_FOR_USER_UPLOAD' for r in results) < 5
    assert report['make_submission']['do_nothing_fills'] == 0
    assert report['validate_submission']['status'] == 'PASS'
    source = directory / 'submission.jsonl'
    assert sha(source) == report['submission_sha256']
    public = Path('outputs/public') / (job + '.jsonl')
    public.parent.mkdir(parents=True, exist_ok=True)
    assert not public.exists()
    public.write_bytes(source.read_bytes())
    deliverables = Path(os.environ['LIFEMATE_DELIVERABLES'])
    deliverables.mkdir(parents=True, exist_ok=True)
    copy = deliverables / public.name
    assert not copy.exists()
    copy.write_bytes(public.read_bytes())
    assert sha(copy) == sha(public) == report['submission_sha256']
    readme = f'{job}: 634 IDs; A152 {report["audio_score"]:.6f}; official format verified; frozen S2 passed; user portal upload pending. SHA256 {sha(public)}.\n'
    (public.parent / (job + '-README.txt')).write_text(readme)
    (deliverables / (job + '-README.txt')).write_text(readme)
candidate = report['s2_candidate']
entry = {'time': now, 'run_id': job, 'status': 'PUBLIC_READY_FOR_USER_UPLOAD' if ready else report['status'], 'samples': 634, 'A152': report['audio_score'], 's2_candidate': candidate, 's2_gate': report['s2_gate'], 'official_call_schema_rejections': official['recorded_call_schema_rejections'], 'public_ready': ready, 'public_score': None, 'promotion': False, 'evidence': str(directory / 'validation.json')}
if ready:
    entry.update(public_file=str(public), submission_sha256=sha(public))
results_path.open('a').write(json.dumps(entry) + '\n')
claim = f'{job}: all 634 retained outputs match their actual call journals; official format PASS, {official["recorded_call_schema_rejections"]} recorded-call schema rejections. Frozen S2 {"PASS" if ready else "FAIL"}: empty {candidate["empty"]}, timeouts {candidate["timeouts"]}, controller prevalidation rejections {candidate["schema_rejections"]}, execution errors {candidate["execution_errors"]}. ' + ('Public bytes copied unchanged for user portal upload.' if ready else 'No public file handoff.') + ' No new inference, changed predictions, changed S2 limits or promotion.'
Path('research/lifemate/V20-FINDINGS.jsonl').open('a').write(json.dumps({'id': job + '-verdict', 'time': now, 'claim': claim, 'evidence': [entry['evidence'], str(official_path)], 'status': 'confirmed'}) + '\n')
board = Path('outputs/handoff/v20/BOARD.md')
lines = board.read_text().splitlines()
for index in (0, 1):
    shard = f'v21-{family}{tag}-public-p{index}-01'
    receipt = json.loads((Path('outputs/kaggle') / shard / 'collected/collection.json').read_text())
    replacement = f'| {shard} | COLLECTED 317;{receipt["gpu_hours_actual"]:.6f} GPUh;full634 S2 {"PASS;public ready" if ready else "FAIL;no handoff"} | {entry["evidence"]} |'
    assert any(line.startswith('| ' + shard + ' |') for line in lines)
    lines = [replacement if line.startswith('| ' + shard + ' |') else line for line in lines]
board.write_text('\n'.join(lines) + '\n')
path = Path('research/lifemate/V21-NOW.md')
lines = path.read_text().splitlines()
lines[0] = f'P2/P3 {job} public634 S2 {"PASS;user upload ready" if ready else "FAIL;no handoff"};A152={report["audio_score"]:.6f};BEST unchanged.'
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
lines[1] = 'RUNNING ' + ','.join(c['account'] + ':' + c['job'] for c in claims if c['status'] == 'running')
lines[7] = 'Next:collect pending C2/C3 audio/public jobs and score each terminal result once;launch only prepared jobs on idle accounts with sufficient live quota;full Docker remains deferred per user.'
if ready:
    lines[8] = 'Waiting user: upload ' + str(public) + ' to public portal and report score; continue other work.'
lines[-1] = 'Updated ' + now
path.write_text('\n'.join(lines) + '\n')
subprocess.run(['git', 'add', 'research/lifemate/V21-NOW.md', 'research/lifemate/V20-FINDINGS.jsonl'], check=True)
subprocess.run(['git', 'add', '-u', 'outputs/handoff/v20/BOARD.md', 'outputs/handoff/v20/RESULTS.jsonl'], check=True)
subprocess.run(['git', 'commit', '-m', 'v21: retain ' + job + ' public verdict'], check=True)
print(json.dumps(entry))
