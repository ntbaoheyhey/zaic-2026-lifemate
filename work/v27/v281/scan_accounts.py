"""Parallel read-only inventory diagnosis; no claims, pushes or cancellations."""
import subprocess
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,HERE
accounts=['acc21','acc18','acc16','acc2','acc6','acc12','acc14','acc19']
def scan(account):
 log=HERE/(account+'-full-inventory.log')
 with log.open('x') as f:r=subprocess.run([str(ROOT/'.venv/bin/python'),str(HERE/'inventory.py'),account],stdout=f,stderr=subprocess.STDOUT)
 print(account,r.returncode,flush=True)
with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(scan,accounts))
