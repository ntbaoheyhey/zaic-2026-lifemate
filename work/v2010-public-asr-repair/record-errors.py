import datetime
import json
from pathlib import Path

now = datetime.datetime.now().astimezone().isoformat()
root = Path('work/v2010-public-asr-repair')
rows = []
for index in (0, 1):
    job = f'v20-i22-public-p{index}'
    folder = Path('outputs/kaggle') / job / 'collected'
    receipt = json.loads((folder / 'collection.json').read_text())
    wall = json.loads((folder / 'wall-result.json').read_text())
    rows.append(dict(job=job, remote_status=receipt['remote_status'], gpu_hours_actual=receipt['gpu_hours_actual'], wall=wall, predictions=0, cause='stage_asr: Missing pinned ASR2 artifact before model load'))
report = dict(time=now, jobs=rows, decision='Diagnose exact ASR2 staging mismatch, then retry with a concrete fix; preserve all failed receipts and inference pins.', summary_stale=True)
(root / 'diagnosis-initial.json').write_text(json.dumps(report, indent=2) + '\n')
results = Path('outputs/handoff/v20/RESULTS.jsonl')
prior = [json.loads(s) for s in results.read_text().splitlines()]
with results.open('a') as stream:
    for row in rows:
        if not any(x.get('run_id') == row['job'] and x.get('status') == 'ERROR_BEFORE_MODEL_LOAD' for x in prior):
            stream.write(json.dumps(dict(time=now, run_id=row['job'], status='ERROR_BEFORE_MODEL_LOAD', cause=row['cause'], gpu_hours_actual=row['gpu_hours_actual'], predictions=0, evidence=f"outputs/kaggle/{row['job']}/collected/collection.json")) + '\n')
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as stream:
    stream.write(json.dumps(dict(id='v2010-public-asr-mount-error', time=now, claim='Both I22 public shards fail before model load:stage_asr cannot locate an exact pinned ASR2 artifact;zero predictions,0.091806389GPUh combined. Preserve receipts and inference pins;diagnose staging before a distinct retry. I24/I25/pairedgold remain RUNNING10:17. Incoming summary omits I22 public/gold work;files govern.', status='confirmed', evidence='work/v2010-public-asr-repair/diagnosis-initial.json')) + '\n')
board = Path('outputs/handoff/v20/BOARD.md')
text = board.read_text().replace('p0acc15/p1acc16 LAUNCHED privately;317each/4hcap;1821tests/Ruff;I22_FAIL/I18STOP/G3ineligible', 'p0/p1 COLLECTED ERROR beforemodel:missing pinnedASR2;0predictions/0.091806389h total;diagnose staging before retry;I22_FAIL/I18STOP/G3ineligible')
text += '\nThis can change decision I22 public recovery: compare ASR2 staging with the measured I22 artifact hashes;both shards failed before model load. Preserve failed attempts,source/model/controller/public inputs and S2/promotion rules;no blind retry.\n'
board.write_text(text)
path = Path('research/lifemate/V20-NOW.md')
lines = path.read_text().splitlines()
lines[0] = 'v20.10 merged prompt active; resumed ' + now
lines[3] = 'I23 STOP;I24acc14/I25acc12 RUNNING10:17,next10:32;800-source pilots unchanged.'
lines[4] = 'Next:diagnose missing pinned ASR2 in both failed public shards;repair before retry;collect due training/gold.'
lines[8] = 'Waiting user:none;publicp0/p1 ERROR0predictions;pairedgoldacc11 RUNNING10:17,next10:32.'
lines[-1] = 'Updated ' + now + ';public errors collected,0.091806389h;no BEST/public score change.'
path.write_text('\n'.join(lines) + '\n')
print(json.dumps(dict(recorded=str(root / 'diagnosis-initial.json'), now_lines=len(lines))))
