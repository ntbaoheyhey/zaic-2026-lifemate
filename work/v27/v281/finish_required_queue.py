"""Complete the remaining required launches, then optional only within cutoff."""
import subprocess,sys,json
from common import ROOT,HERE,load,job,now
for key,kind in [('s83','public'),('s83','merge'),('s84','public'),('s84','merge')]:
 name=job(key,kind);work=HERE/('measurements' if kind=='public' else 'exports')/name
 assert not (work/'launch/push-attempt.json').exists(),name+' already attempted'
 if now().hour>=15 or (key=='s84' and (now().hour,now().minute)>=(14,53)):
  print(json.dumps({'time':now().isoformat(),'job':name,'not_launched':'15:00cutoff or insufficient time for optional public/export pair'}),flush=True);break
 log=HERE/(key+'-'+kind+'-required-queue.log');assert not log.exists()
 print(json.dumps({'time':now().isoformat(),'BEGIN':name}),flush=True)
 with log.open('x') as f:r=subprocess.run([str(ROOT/'.venv/bin/python'),str(HERE/'push.py'),key,kind],stdout=f,stderr=subprocess.STDOUT)
 print(json.dumps({'time':now().isoformat(),'END':name,'exit_code':r.returncode}),flush=True)
 if r.returncode:sys.exit(r.returncode)
 assert load(work/'launched.json')['private_group_shared']
 subprocess.run([str(ROOT/'.venv/bin/python'),str(HERE/'state.py')],check=True)
