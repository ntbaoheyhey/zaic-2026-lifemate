import base64,hashlib,json,os,sys
from pathlib import Path
from collections import Counter
sys.path[:0]=['.worktrees/train/scripts','.worktrees/train/src']
from v21_noise import paired_rows
load=lambda p:json.loads(Path(p).read_text())
root=Path(os.environ['LIFEMATE_DATA_ROOT']);out=Path('outputs/handoff/v20/v21-noisy-pairs-01')
assert not out.exists(),'Preserve existing output'
raw={r['id']:r for r in map(json.loads,(root/'train/train.jsonl').read_text().splitlines())}
planpath=Path('kaggle/jobs/v21-c2-seg01-r02/plan.local.json');plan=load(planpath)
cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']))
sources=[json.loads(r) for r in base64.b64decode(plan['files']['bundle/messages.jsonl']).splitlines()]
complete=load('outputs/handoff/v20/v21-zipformer-train/complete.json');assert complete['status']=='complete'
transcripts={r['audio']:r['text'] for r in map(json.loads,Path('outputs/handoff/v20/asr-screen/Zipformer-30M-RNNT-6000h/segments.jsonl').read_text().splitlines())}
for row in map(json.loads,Path('outputs/handoff/v20/v21-zipformer-train/transcripts.jsonl').read_text().splitlines()):
 assert row['audio'] not in transcripts
 transcripts[row['audio']]=row['text']
assert len(transcripts)==complete['total']==5036
rows,decisions=paired_rows(sources,raw,transcripts,cfg['excluded_ancestry'])
out.mkdir();data=''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows)
(out/'messages.jsonl').write_text(data)
(out/'decisions.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in decisions))
report={'sources_considered':len(decisions),'source_pairs':len(rows)//2,'training_rows':len(rows),
 'clean_fraction':0.5,'noisy_fraction':0.5,'decision_counts':dict(Counter(r['reason'] for r in decisions)),
 'excluded_ancestry':cfg['excluded_ancestry'],'heldout_panels':cfg['heldout_panels'],
 'messages_sha256':hashlib.sha256(data.encode()).hexdigest(),'source_plan_sha256':hashlib.sha256(planpath.read_bytes()).hexdigest(),
 'zipformer_revision':complete['model']['revision'],'zipformer_license':complete['model']['license'],
 'observations_and_targets_unchanged':True,'all_user_turns_replaced':True,'training_public_or_private_sources':0,
 'filter':'Exclude empty ASR turns or gold-spoken required numeric slots absent from all noisy turns and prior visible observations. Keep name errors. No manual audit gate.',
 'mix':'One retained clean and one noisy trajectory for each eligible original source; whole pairs excluded only for the recorded empty/numeric condition.'}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['excluded_ancestry','heldout_panels']}))
