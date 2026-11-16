import json,shutil
from pathlib import Path
from kaggle_common import BUS,load,atomic_json,locked,now
stamp=now().isoformat()
fields=load('work/v23b/v23b-asr-all-wpm-01-fields.json')
progress=fields.get('final-six progress',fields.get('final progress',{}))
with locked(BUS/'B2A.json'):
    d=load(BUS/'B2A.json');d['asr_all_candidate']['live_progress']=progress;d['asr_all_candidate']['live_observed_at']=stamp
    free=shutil.disk_usage('.').free/1024**3
    d['disk_notice'].update(free_gib=round(free,2),time=stamp,shortfall_gib=max(0,80-free))
    d['updated']=stamp;atomic_json(BUS/'B2A.json',d)
with locked(BUS/'DISK.md'):
    p=BUS/'DISK.md'
    with p.open('a') as f:f.write('\n## B '+stamp+'\n\nFree: '+format(free,'.2f')+' GiB; floor80 GiB. No cleanup required. No tensors downloaded.\n')
with locked(BUS/'B-NOW.md'):
    p=BUS/'B-NOW.md';lines=p.read_text().splitlines()
    for i,line in enumerate(lines):
        if line.startswith('B4 RUNNING'):lines[i]=f"B4 RUNNING acc19;epoch{progress.get('epoch')} step{progress.get('step')}/1890;skips{progress.get('skipped')};F5-c1646 alpha1 public on acc20."
        if line.startswith('Next:'):lines[i]='Next:collect OOM parity;commit only after GPU proof;collect B4 and run F5 public when ready;NO PACKAGING.'
    lines[-1]='Updated: '+stamp;p.write_text('\n'.join(lines)+'\n')
