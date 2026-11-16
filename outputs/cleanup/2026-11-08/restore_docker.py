"""Rebuild retired v16 image functionality from preserved source and verified BEST weights.
Docker build timestamps may produce a different image ID; old identity stays in the tombstone.
"""
import pathlib,json,subprocess,hashlib,os
R=pathlib.Path(__file__).resolve().parents[3];O=pathlib.Path(__file__).resolve().parent;D=O/'docker-v16-source'
for x in json.loads((O/'docker-v16-source-manifest.json').read_text()):
 if x.get('retained_source'):
  p=R/x['retained_source'];h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
  assert h.hexdigest()==x['sha256']
  dest=D/x['path'];assert not dest.exists();subprocess.run(['cp','-c',str(p),str(dest)],check=True)
subprocess.run(['docker','build','--platform','linux/amd64','-t','lifemate:pipeline-03-v16-restored','-f',str(O/'Dockerfile.v16-restore'),str(D/'lifemate')],check=True)
