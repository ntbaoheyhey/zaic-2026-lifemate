"""Close the immutable B2 collections once and publish the local slot audits."""
import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v22_asr_screen_report import measure_collection, report

bus = Path('outputs/handoff/v22')
assert not (bus/'B2.done').exists(), 'B2 already complete; do not score it again'
jobs = ['v22b-asr-whisper-small-01', 'v22b-asr-whisper-large-02', 'v22b-asr-qx-03']
rows, retained = [], []
for job in jobs:
    folder = Path('outputs/kaggle')/job/'collected'
    epochs, checkpoints = measure_collection(Path.home()/'Downloads/train+public_test', bus/'asr-data', folder)
    rows.extend(epochs)
    retained.extend(checkpoints)
assert {r['model'] for r in retained} == {'W-PM','W-T','W-PL','W-L3','Q-X'}
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
screen_claims = [c for c in claims if c.get('session')=='V22B' and c['job'].startswith(('v22b-asr-whisper-','v22b-asr-qx-'))]
assert all(c['status']=='done' for c in screen_claims)
hours = sum(c['physical_gpu_hours_actual'] for c in screen_claims)
assert hours <= 20
markdown, selection = report(rows, retained)
assert selection['selected'], 'No passing checkpoint: follow the prescribed extension rule'
markdown = markdown.replace('This report does not mark B2 complete or promote an ASR.', 'B2 is complete. Task-score promotion remains pending B3.')
markdown += '\nTraining requested eight epochs per candidate; only fully evaluated epochs retained before each hard cap are listed. Unfinished epochs are excluded.\n'
markdown += f'\nTotal physical GPU-hours, including diagnosed failed attempts: {hours:.6f} / 20.\n'
(bus/'asr-screen.md').write_text(markdown)
atomic_json(bus/'asr-screen.json', {'epochs':rows,'retained':retained,'physical_gpu_hours':hours,**selection})
now = datetime.datetime.now().astimezone().isoformat()
results = bus/'RESULTS.jsonl'
existing = [json.loads(line) for line in results.read_text().splitlines()]
keys = {(r.get('job'),r.get('model'),r.get('epoch'),r.get('metric')) for r in existing}
for row in rows:
    key = (row['job'],row['model'],row['epoch'],'ASR_DEV_CER')
    if key not in keys:
        record = {'session':'B','time':now,'model':row['model'],'recipe':'Collected source-isolated ASR screen; complete held-out epoch','epoch':row['epoch'],'metric':'ASR_DEV_CER','value':row['cer'],'clips':534,'job':row['job'],'name_slots_lost':row['name_slots_lost'],'number_slots_lost':row['number_slots_lost'],'decode_seconds_per_sample':row['decode_seconds_per_sample']}
        with results.open('a') as handle: handle.write(json.dumps(record)+'\n')
for row in retained:
    key = (row['job'],row['model'],row['epoch'],'ASR_DEV_retained_audit')
    if key not in keys:
        record = {'session':'B','time':now,'recipe':'Locally audited immutable retained checkpoint; no new inference','metric':'ASR_DEV_retained_audit','value':row['passes_screen'],**{k:v for k,v in row.items() if k!='best_receipt'}}
        with results.open('a') as handle: handle.write(json.dumps(record)+'\n')
decision = {'session':'B','time':now,'status':'PASS_SCREEN','physical_gpu_hours':hours,'physical_gpu_hour_cap':20,'asr_promoted':False,'report':'outputs/handoff/v22/asr-screen.md',**selection}
atomic_json(bus/'B2.done', decision)
handoff = json.loads((bus/'B2A.json').read_text())
handoff['updated']=now
handoff['status']='B2_DONE_B3_READY'
handoff['asr_screen'].update(status='COMPLETE',collected_jobs=jobs,full_dev_metrics_pending=False,physical_gpu_hours_actual=hours,selected=selection['selected'],second=selection['second'],report=decision['report'])
atomic_json(bus/'B2A.json', handoff)
state=(bus/'B-NOW.md').read_text().splitlines()
selected=selection['selected']
state[0]='Step: B2 DONE; B3 ready for paired A152 with C2-c1178; B6 DONE.'
state[1]='Running: no V22B GPU jobs; all B2 screen evidence collected, model tensors remain on Kaggle.'
state[2]='Next: freeze and launch v22b-asr-pair-01 on acc20; selected '+selected['model']+' plus ASR2 control, shared cap3 physical GPU-h.'
state[4]=f"ASR: selected {selected['model']} epoch{selected['epoch']} CER{selected['cer']:.4%}; names{selected['name_slots_lost']}/26,numbers{selected['number_slots_lost']}/17; promotion pending B3."
state[-1]='Updated: '+now
(bus/'B-NOW.md').write_text('\n'.join(state)+'\n')
print(json.dumps({'status':'B2_DONE','selected':{k:selected[k] for k in ['model','epoch','cer','name_slots_lost','number_slots_lost']},'second':None if not selection['second'] else selection['second']['model'],'physical_gpu_hours':hours}))
