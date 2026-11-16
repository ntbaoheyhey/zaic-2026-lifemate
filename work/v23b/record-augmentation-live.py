"""Record each exposed full-dev epoch without waiting for final collection."""
from pathlib import Path
import json

from kaggle_common import BUS, load, locked, atomic_json, now, sha
from v22_results import append_results
from v23_asr_measurements import live_augmentation_epochs, augmentation_epoch_row, augmentation_gate

JOB = 'v23b-asr-wpm-augmentation-01'
if (BUS/'asr-wpm-augmentation-v23.json').exists():
    print('AUGMENTATION_ALREADY_COLLECTED')
    raise SystemExit(0)
log = Path('work/v23b') / (JOB + '-live.log')
metrics = live_augmentation_epochs(log.read_text())
fields_path = log.with_name(JOB + '-fields.json')
fields = load(fields_path) if fields_path.exists() else {}
progress = fields.get('W-PM progress', {})
stamp = now().isoformat()
rows = [augmentation_epoch_row(metric, JOB, stamp) for metric in metrics]
added = append_results(BUS/'RESULTS.jsonl', rows)
record = {
    'job': JOB, 'time': stamp, 'status': 'RUNNING',
    'source_log': str(log), 'source_log_sha256': sha(log),
    'epochs': {str(m['epoch']): {k: m[k] for k in ('epoch','cer','empty','clips','step','skipped')} for m in metrics},
    'eligible_epochs': [m['epoch'] for m in metrics if augmentation_gate(m['cer'], m['empty'])],
    'dev_cer_max': 0.0602, 'empty_max': 0,
    'training_progress': {k: progress[k] for k in ('epoch', 'step', 'skipped', 'elapsed') if k in progress},
    'note': 'Live worker exposes best.json; unexposed non-best epoch metrics remain unknown until collection. No running source or weights were changed.',
}
atomic_json(BUS/'v23-B7-live-epochs.json', record)
with locked(BUS/'B2A.json'):
    data=load(BUS/'B2A.json');data['B7_live_epochs']=record;data['updated']=stamp
    atomic_json(BUS/'B2A.json',data)
if metrics and progress:
    latest = metrics[-1]
    with locked(BUS/'B-NOW.md'):
        path = BUS/'B-NOW.md'
        lines = path.read_text().splitlines()
        status = (f'B7:epoch{progress.get("epoch")} step{progress.get("step")}/'
                  f'{progress.get("skipped")}skip;latest dev e{latest["epoch"]} '
                  f'CER{latest["cer"]:.6%},{latest["empty"]}empty;gate<=6.02%/0empty.')
        lines = [status if line.startswith('B7:') else line for line in lines]
        lines[-1] = 'Updated: ' + stamp
        assert len(lines) <= 14
        path.write_text('\n'.join(lines) + '\n')
print(json.dumps({'job':JOB,'added':added,'epochs':record['epochs'],'eligible_epochs':record['eligible_epochs']}))
