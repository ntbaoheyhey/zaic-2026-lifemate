import importlib.util
import json
import sys
from pathlib import Path
from autopilot_state import now

job=sys.argv[1]
root=Path("outputs/kaggle")/job
state=json.loads(Path("outputs/train-state.json").read_text())
assert state["user_paused"] is False
entry=next(j for j in state["kaggle_jobs"] if j["id"]==job)
assert entry["status"] in ("COMPLETE","ERROR","CANCELLED","CANCEL_ACKNOWLEDGED"), "Collect only confirmed terminal output"
meta=json.loads((root/"kernel/kernel-metadata.json").read_text())
assert meta["is_private"] is True
spec=importlib.util.spec_from_file_location("cli_local",Path("outputs/kaggle/v72-b-onboard.local.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
t=now().replace(":", "-")
result=m.cli(entry["account"],["kernels","files",meta["id"],"--format","json","--page-size","200"],root/("terminal-files-"+t+".local.json"))
assert result.returncode==0, "File inventory failed; inspect private log"
pattern=r"(?:^|/)(?:lora-epoch/(?:run|summary)\.json|heldout-result/(?:run|summary)\.json)$"
result=m.cli(entry["account"],["kernels","output",meta["id"],"-p",str(root/"results"),"--file-pattern",pattern,"--page-size","200","--quiet"],root/("terminal-download-"+t+".local.log"))
assert result.returncode==0, "Metadata download failed; inspect private log"
print(json.dumps({"job":job,"account":entry["account"],"terminal_status":entry["status"],"metadata_downloaded":True,"metadata_files":len(list((root/"results").rglob("*.json"))),"at":now()}))
