import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=['src','scripts']
from lifemate import cli
from lifemate.run_io import atomic_json
base=json.loads(Path('outputs/v11-p/quota-gold-supervised-plan-01.json').read_text())
job='v11-p-main-repair-gold152-01'
rules=Path('research/lifemate/v8-r34-rules.json')
assert hashlib.sha256(rules.read_bytes()).hexdigest()=='f8d173bb3d0c6bd2319110be8d8c3f8ab852cd784eb43c4f21dd718087fc8343'
command=['.venv-full/bin/python','-m','lifemate.cli',*base['command'][base['command'].index('infer'):],'--repair-env-arguments',str(rules)]
command[command.index('--output')+1]=f'outputs/v11-p/{job}.jsonl'
assert not Path(command[command.index('--output')+1]).exists()
control_path=Path('outputs/v10-d/main-gold152-01.run.json')
control=json.loads(control_path.read_text())
assert control['status']=='complete' and control['samples']==152
for name,expected in control['source_sha256'].items():
 assert hashlib.sha256((Path('src/lifemate')/name).read_bytes()).hexdigest()==expected
calls=[]
def intercept(args,rows,root,split,catalog,budget,transcripts,asr_path):
 assert len(rows)==152 and args.backend=='mlx' and args.controller=='native'
 assert args.repair_env_arguments==str(rules) and transcripts is None and asr_path is None
 assert args.timeout==60 and args.fewshot_token_budget==2048 and args.fewshot_bank=='outputs/e5-fewshot-bank-v4-02'
 calls.append({'samples':len(rows),'model_loaded':False,'ToolEnv_created':False,'mode':'gold','repair_rules_sha256':hashlib.sha256(rules.read_bytes()).hexdigest()})
with patch.object(sys,'argv',['lifemate',*command[3:]]),patch.object(cli,'run_inference',side_effect=intercept):
 cli.main()
assert len(calls)==1
out=Path('outputs/v11-p/repair-gold-supervised-plan-01.json');assert not out.exists()
plan={'job':job,'status':'planned-not-launched','command':command,'control':'outputs/v10-d/main-gold152-01.jsonl','control_run_sha256':hashlib.sha256(control_path.read_bytes()).hexdigest(),'rules_sha256':hashlib.sha256(rules.read_bytes()).hexdigest(),'supervisor_command':['.venv-full/bin/python','scripts/p11_mac_job.py','--job',job,'--output',f'outputs/v11-p/{job}-supervisor','--seconds','6900','--',*command],'environment':{'PYTHONPATH':'src:scripts'},'prerequisite':'Only after P2/P3 and R Mac turn coordination; current BEST matches mainE5; same-day exact control; mkdir lock; disk>=120GiB; control source hashes unchanged','gold_gate':'delta>=1 to audio; audioDelta>0,CIlo>-.5,falseempty<=+2 to Kaggle','preflight':calls[0]}
atomic_json(out,plan);print(json.dumps(plan['preflight']))
