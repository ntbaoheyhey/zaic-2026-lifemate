import hashlib,json,runpy,sys
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=['src','scripts']
from lifemate import cli,fewshot
from lifemate.run_io import atomic_json
from autopilot_state import now
base=json.loads(Path('outputs/v11-p/anchor-gold-supervised-plan-01.json').read_text())
control=json.loads(Path('outputs/v10-d/main-gold152-01.run.json').read_text())
for name,expected in control['source_sha256'].items():assert hashlib.sha256((Path('src/lifemate')/name).read_bytes()).hexdigest()==expected
command=base['command'];del command[2:4];command[1]='scripts/p11_reverse_fewshot.py'
job='v11-p-main-reverse-gold152-01';command[command.index('--output')+1]=f'outputs/v11-p/{job}.jsonl'
seen=[]
def inspect(args,rows,root,split,catalog,budget,transcripts,asr):
 assert len(rows)==152 and asr is None and transcripts is None and args.timeout==60
 assert args.fewshot_token_budget==2048 and not Path(args.output).exists()
 bank=fewshot.FewShotBank(args.fewshot_bank)
 assert bank.pin['v11_policy']=='bm25_reverse' and len(bank.examples)==530
 assert fewshot.FewShotBackend.__name__=='ReverseBackend'
 assert all(bank.pin[k]==v for k,v in control['config']['fewshot_provenance'].items())
 seen.append({'samples':len(rows),'pin':bank.pin,'passed':True,'model_loaded':False,'ToolEnv_created':False})
original=fewshot.FewShotBank,fewshot.FewShotBackend
try:
 with patch.object(sys,'argv',command[1:]),patch.object(cli,'run_inference',side_effect=inspect):runpy.run_path(command[1],run_name='__main__')
finally:fewshot.FewShotBank,fewshot.FewShotBackend=original
assert len(seen)==1
plan={'job':job,'created_at':now(),'status':'planned-not-launched','command':command,'supervisor_command':['.venv-full/bin/python','scripts/p11_mac_job.py','--job',job,'--output',f'outputs/v11-p/{job}-supervisor','--seconds','6900','--',*command],'environment':{'PYTHONPATH':'src:scripts'},'mechanism_control':'outputs/v11-p/v11-p-main-bm25-gold152-01.jsonl','qualification_control':'outputs/v10-d/main-gold152-01.jsonl','prerequisite':'After P2/P3/P4/MMR only; refresh same-day mainE5 and BM25 controls/source/model hashes. Preserve paused flag; R slot coordination; mkdir shared lock; disk>=120GiB; max6900s. Require scorer explicitly identifying bm25_reverse before launch. No live quality evidence yet.','gold_gate':'Reverse minus BM25 delta>=1 before audio; require positive gain versus same-day mainE5. Audio vsmainE5 delta>0/CIlo>-.5/falseempty<=+2 and positive gain vsBM25. Kaggle before BEST.','preflight':seen[0],'source_files_verified':len(control['source_sha256'])}
p=Path('outputs/v11-p/reverse-gold-supervised-plan-01.json');assert not p.exists();atomic_json(p,plan)
print(json.dumps({'plan':str(p),'source_files_verified':plan['source_files_verified'],'preflight':seen[0]}))
