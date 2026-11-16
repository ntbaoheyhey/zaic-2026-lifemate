import sys,json
from pathlib import Path
root=Path.cwd();sys.path[:0]=[str(root/'outputs/handoff/v22/A/g1/operations-source-v1'),str(root/'outputs/kaggle/group-sharing-20261105-01'),str(root/'.worktrees/train/scripts'),str(root/'.worktrees/train/src')]
from v25_collect import authenticate
from share_records import metadata
api=authenticate(root,'acc14');rows=[]
for k in api.kernels_list(mine=True,page_size=100):
 ref=k.ref
 try:status=str(api.kernels_status(ref).status).split('.')[-1]
 except Exception as e:status=type(e).__name__
 if status not in {'COMPLETE','ERROR','CANCELLED','CANCEL_ACKNOWLEDGED'}:
  with api.build_kaggle_client() as c:d=metadata(c,{'kind':'kernels','ref':ref})
  row={'ref':ref,'status':status,'enableGpu':d.get('enableGpu'),'currentVersionNumber':d.get('currentVersionNumber'),'lastRunTime':d.get('lastRunTime')};rows.append(row)
  print(json.dumps({**row,'ref':ref.split('/')[-1]}),flush=True)
(root/'work/v27/acc14-live-extra.json').write_text(json.dumps(rows,indent=2)+'\n')
