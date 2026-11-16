import hashlib,json,sys
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=['src','scripts']
from lifemate import cli,fewshot
from p11_fewshot_policy import PolicyBank,main as policy_main
from lifemate.run_io import atomic_json
control=json.loads(Path('outputs/v10-d/main-gold152-01.run.json').read_text())
for name,expected in control['source_sha256'].items():assert hashlib.sha256((Path('src/lifemate')/name).read_bytes()).hexdigest()==expected
results=[]
original=fewshot.FewShotBank,fewshot.FewShotBackend
for arm in ['quota','anchor']:
 plan_path=Path(f'outputs/v11-p/{arm}-gold-supervised-plan-01.json');plan=json.loads(plan_path.read_text())
 def inspect(args,rows,root,split,catalog,budget,transcripts,asr):
  assert len(rows)==152 and args.timeout==60 and args.fewshot_token_budget==2048 and asr is None and transcripts is None
  assert not Path(args.output).exists()
  bank=fewshot.FewShotBank(args.fewshot_bank)
  assert isinstance(bank,PolicyBank) and bank.policy==arm and len(bank.examples)==530
  assert all(bank.pin.get(k)==v for k,v in control['config']['fewshot_provenance'].items())
  if arm=='quota':assert bank.empty_threshold is None
  results.append({'arm':arm,'plan':str(plan_path),'plan_sha256':hashlib.sha256(plan_path.read_bytes()).hexdigest(),'samples':152,'bank':530,'pin':bank.pin,'model_loaded':False,'ToolEnv_created':False,'passed':True})
 try:
  with patch.object(sys,'argv',plan['command'][1:]),patch.object(cli,'run_inference',side_effect=inspect):policy_main()
 finally:fewshot.FewShotBank,fewshot.FewShotBackend=original
out=Path('outputs/v11-p/p2-policies-cli-preflight-01.json');assert not out.exists();atomic_json(out,{'results':results,'source_files_verified':len(control['source_sha256']),'no_models_started':True})
print(json.dumps([{k:r[k] for k in ['arm','samples','bank','passed']} for r in results]))
