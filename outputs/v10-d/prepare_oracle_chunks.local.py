import json
from pathlib import Path
plan={'job':'d10-main-oracle-chunks-02','max_seconds':6900,'stages':[]}
root='../../../Downloads/train+public_test';py='.venv-full/bin/python'
def stage(ident,cmd,outputs,minimum):
 return {'id':ident,'command':cmd,'log':f'outputs/v10-d/{ident}.log','fresh_outputs':outputs,'minimum_remaining_seconds':minimum}
plan['stages'].append(stage('main-empty-recheck-02',[py,'scripts/diagnostic_empty_recheck_v10.py','--root',root,'--control','outputs/v10-d/main-gold152-01.jsonl','--output','outputs/v10-d/main-empty-recheck-02.jsonl'],['outputs/v10-d/main-empty-recheck-02.jsonl'],900))
plan['stages'].append(stage('main-empty-score-02',[py,'scripts/diagnose_v10.py','arm','--root',root,'--predictions','outputs/v10-d/main-empty-recheck-02.jsonl','--output','outputs/v10-d/main-empty-diagnosis-02.json'],['outputs/v10-d/main-empty-diagnosis-02.json'],30))
for mode in ['names','sequence']:
 for i in range(4):
  ident=f'main-oracle-{mode}-part{i+1}-02';output=f'outputs/v10-d/{ident}.jsonl'
  plan['stages'].append(stage(ident,[py,'scripts/diagnostic_oracles_v10.py','--root',root,'--model','models/v10-d-main-4bit','--mode',mode,'--offset',str(i*38),'--limit','38','--output',output],[output],2400))
 ident=f'main-oracle-{mode}-merge-02'
 plan['stages'].append(stage(ident,[py,'outputs/v10-d/merge_oracle_chunks.local.py',mode],[f'outputs/v10-d/main-oracle-{mode}-02.jsonl'],30))
 plan['stages'].append(stage(f'main-oracle-{mode}-score-02',[py,'scripts/diagnose_v10.py','arm','--root',root,'--predictions',f'outputs/v10-d/main-oracle-{mode}-02.jsonl','--output',f'outputs/v10-d/main-oracle-{mode}-diagnosis-02.json'],[f'outputs/v10-d/main-oracle-{mode}-diagnosis-02.json'],30))
p=Path('outputs/v10-d/main-oracle-plan-02.json');p.open('x').write(json.dumps(plan,indent=2)+'\n')
