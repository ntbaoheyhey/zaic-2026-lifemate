"""Read immutable resource metadata for the exact executed G1d/F5 lineage."""
import json
import sys
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/p) for p in ('scripts','src','outputs/handoff/v22/A/g1/operations-source-v1','outputs/kaggle/group-sharing-20261105-01')]
from v25_collect import authenticate
from share_records import metadata
from lifemate.run_io import atomic_json
load=lambda p:json.loads(Path(p).read_text())
claims=load(root/'outputs/handoff/kaggle-claims.json')['claims']
out=root/'work/v27/g1d-resource-metadata'
out.mkdir(exist_ok=True)
for job in ('v22a-f5-seg02-r02','v26a-g1d-pilot-03','v27b-g1d-first-merge-01'):
    target=out/(job+'.json')
    assert not target.exists()
    claim=next(c for c in claims if c['job']==job)
    api=authenticate(root,claim['account'])
    with api.build_kaggle_client() as client:
        kernel=metadata(client,{'kind':'kernels','ref':claim['kernel_slug']})
        assert kernel['isPrivate'] and kernel['currentVersionNumber']==1
        resources=[]
        for kind,key in [('datasets','datasetDataSources'),('kernels','kernelDataSources')]:
            for ref in kernel[key]:
                m=metadata(client,{'kind':kind,'ref':ref})
                assert m['isPrivate'] and m['currentVersionNumber']==1
                resources.append({'kind':kind,'ref':ref,'metadata':m})
    atomic_json(target,{'time':datetime.now().astimezone().isoformat(),'job':job,'kernel':kernel,'resources':resources})
    print(json.dumps({'job':job,'version':1,'resources':len(resources),'private':True}),flush=True)
