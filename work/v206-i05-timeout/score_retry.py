"""Score only the completed fixed H50 specialist probe using local labels."""
import argparse,base64,json,os,sys
from pathlib import Path
sys.path[:0]=['scripts','src']
from v20_score_g0 import collect_panel,rollout_metric,sha
from lifemate.data import load_runtime,read_jsonl,tools_from_catalog

def verdict(panel):
 if not panel['complete']:return 'INCOMPLETE'
 return 'PASS' if panel['score']>=60 and panel['execution_errors']==0 else 'FAIL'

def main():
 p=argparse.ArgumentParser();p.add_argument('--job',default='v20-i05-specialist-h50-02');p.add_argument('--self-test',action='store_true');a=p.parse_args()
 if a.self_test:
  assert verdict({'complete':False})=='INCOMPLETE'
  assert verdict({'complete':True,'score':60,'execution_errors':0})=='PASS'
  assert verdict({'complete':True,'score':59.9999,'execution_errors':0})=='FAIL'
  assert verdict({'complete':True,'score':100,'execution_errors':1})=='FAIL'
  print(json.dumps({'gate_boundary_cases':4,'status':'PASS'}));return
 output=Path('outputs/handoff/v20/i05-specialist-h50-02-verdict');assert not output.exists()
 job=Path('kaggle/jobs')/a.job;collected=Path('outputs/kaggle')/a.job/'collected';plan=json.loads((job/'plan.local.json').read_text());receipt=json.loads((collected/'input-provenance.json').read_text())
 assert receipt['job']==a.job and receipt['plan_sha256']==sha(job/'plan.local.json')
 assert receipt['file_pins']==plan['pins'] and receipt['model']==plan['model'] and receipt['training'] is False and receipt['extra_thinking_prefix'] is False and receipt['empty_think_suffix'] is True
 cfg=json.loads(base64.b64decode(plan['files']['bundle/config.json']));ids=cfg['panels']['h50'];assert len(ids)==len(set(ids))==50
 root=Path(os.environ['LIFEMATE_DATA_ROOT']);raw={r['id']:r for r in read_jsonl(root/'train/train.jsonl')};runtime=load_runtime(root,'train');catalog=tools_from_catalog(root,'train')
 panel=collect_panel([collected/f'shard-{i}/h50.jsonl' for i in (0,1)],ids)
 metric=rollout_metric(panel,ids,root,raw,catalog,runtime)
 report={'job':a.job,'status':verdict(metric),'h50':metric,'training':False,'fixed_gate':{'h50':60,'execution_errors':0},'g0_pass':False,'long_training_authorized':False,'promotion':False,'plan_sha256':sha(job/'plan.local.json'),'collection_sha256':sha(collected/'collection.json'),'provenance_sha256':sha(collected/'input-provenance.json')}
 output.mkdir(parents=True);(output/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({'job':a.job,'status':report['status'],'h50':{k:metric.get(k) for k in ['complete','score','timeouts','execution_errors','median_seconds']}}))
if __name__=='__main__':main()
