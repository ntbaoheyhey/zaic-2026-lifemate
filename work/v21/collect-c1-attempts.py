import os,json,hashlib
from pathlib import Path
mapping=json.loads(Path("kaggle/accounts.local.json").read_text());folder=Path(mapping["acc17"]).expanduser();os.environ["KAGGLE_CONFIG_DIR"]=str(folder);os.environ["KAGGLE_API_TOKEN"]=(folder/"access_token").read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api=KaggleApi();api.authenticate()
job="v21-c1-seg01-r02";claim=next(c for c in json.loads(Path("outputs/handoff/kaggle-claims.json").read_text())["claims"] if c["job"]==job)
out=Path("outputs/kaggle")/job/"recovery-evidence";out.mkdir(exist_ok=False)
files,cursor=api.kernels_output(claim["kernel_slug"]+"/1",str(out),file_pattern=r"^probe/h20-attempts/[0-9]+/(input|outcome|progress|result)[.]json$",quiet=True,force=False,page_size=100)
assert not cursor
receipt={"job":job,"files_sha256":{str(Path(p).relative_to(out)):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files},"model_weights_downloaded":False}
(out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps({"job":job,"files":list(receipt["files_sha256"])}))
