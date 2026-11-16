import json
from pathlib import Path
base=Path('outputs/v10-d');old=json.loads(Path('outputs/dev-ab.json').read_text());ids=old['partitions']['dev-A'];assert len(ids)==152
plan={'job':'d10-main-audio-chunks-01','max_seconds':6900,'stages':[]}
cmd=json.loads((base/'main-gold152-01.launch.json').read_text())['command']
for i in range(4):
 manifest=base/f'dev-a-part{i+1}-01.json'
 manifest.open('x').write(json.dumps({'version':1,'dataset_sha256':old['dataset_sha256'],'partitions':{'dev-A':ids[i*38:(i+1)*38]},'source':'outputs/dev-ab.json','diagnostic_chunk':i+1},indent=2)+'\n')
 ident=f'main-audio-part{i+1}-01';out=base/f'{ident}.jsonl';c=cmd[:]
 c[c.index('--manifest')+1]=str(manifest);c[c.index('--output')+1]=str(out)
 c+=['--asr-model','models/v7-b-asr2-8bit-01','--asr-language','Vietnamese']
 plan['stages'].append({'id':ident,'command':c,'log':str(out.with_suffix('.log')),'fresh_outputs':[str(out)],'minimum_remaining_seconds':2500})
plan['stages'].append({'id':'main-audio-merge-01','command':['.venv-full/bin/python','outputs/v10-d/merge_audio_chunks.local.py'],'log':str(base/'main-audio-merge-01.log'),'fresh_outputs':[str(base/'main-audio152-01.jsonl')],'minimum_remaining_seconds':30})
plan['stages'].append({'id':'main-audio-score-01','command':['.venv-full/bin/python','scripts/diagnose_v10.py','arm','--root','../../../Downloads/train+public_test','--predictions',str(base/'main-audio152-01.jsonl'),'--output',str(base/'main-mac-audio-diagnosis-01.json')],'log':str(base/'main-audio-score-01.log'),'fresh_outputs':[str(base/'main-mac-audio-diagnosis-01.json')],'minimum_remaining_seconds':30})
(base/'main-audio-plan-01.json').open('x').write(json.dumps(plan,indent=2)+'\n')
