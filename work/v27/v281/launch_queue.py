"""Sequential remaining checked launches; fail closed on first failure."""
import subprocess,sys,json
from common import ROOT,HERE,REGISTRY,load,job,now
queue=[('s81','merge'),('s82','public'),('s83','public'),('s83','merge'),('s84','public'),('s84','merge')]
for key,kind in queue:
 name=job(key,kind);work=HERE/('measurements' if kind=='public' else 'exports')/name
 assert not (work/'launch/push-attempt.json').exists(),name+' already attempted; reconcile instead'
 assert now().hour<15,'15:00 cutoff reached'
 log=HERE/(key+'-'+kind+'-queue-launch.log');assert not log.exists()
 print(json.dumps({'time':now().isoformat(),'stage':'BEGIN','job':name}),flush=True)
 with log.open('x') as f:r=subprocess.run([str(ROOT/'.venv/bin/python'),str(HERE/'push.py'),key,kind],stdout=f,stderr=subprocess.STDOUT)
 print(json.dumps({'time':now().isoformat(),'stage':'END','job':name,'exit_code':r.returncode,'log':str(log.relative_to(ROOT))}),flush=True)
 if r.returncode:sys.exit(r.returncode)
 assert load(work/'launched.json')['private_group_shared']
 subprocess.run([str(ROOT/'.venv/bin/python'),str(HERE/'state.py')],check=True)
