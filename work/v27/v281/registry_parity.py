"""Preregister output-independent five-job parity pattern; no GPU action."""
from common import ROOT,HERE,REGISTRY,job,now,write
rows=[]
for key in REGISTRY:
 for mode,shard in [('p50',0),('p50',1),('p30',0),('p30',1),('notebook',0)]:
  rows.append({'candidate':key,'job':f'v27b-{key}-{mode}-p{shard}-01','mode':mode,'shard':shard,'seconds':30 if mode=='p30' else 50,'attempt':1,'account':None,'launch_prerequisites':['actual checked public output','actual checked export metadata','independent source/plan checker','fresh private access, full inventory and quota admission'],'reference_public_job':job(key),'export_job':job(key,'merge'),'source_commit':'f616445c4b17ac671406813d2f2d62c9853b3f4' if False else 'f616445c4b17ac671406813d2f2d62c985e3b3f4','selection':'First attempt; no output-similarity reselection','public_score_required_before_parity':False})
write(HERE/'parity-registry.json',{'time':now().isoformat(),'authority':'v28.1 W4b','jobs':rows,'note':'Account/runtime cap assigned before each launch using fresh actual quota and conservative measured timing; no candidate-score requirement; no launch approval from this registry alone'})
print('Preregistered5parityjobs per candidate; actual output/export required')
