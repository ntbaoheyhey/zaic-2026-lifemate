from pathlib import Path
import json
import re
import shutil
import subprocess
import tarfile
from autopilot_state import atomic_write
from kaggle_preflight import preflight

job = "v8-r-main-common-s2-01"
root = Path("outputs/kaggle") / job
tracked = Path("kaggle/jobs") / job
notebook = json.loads((tracked / "notebook.ipynb").read_text())
cell = "".join(notebook["cells"][1]["source"])
cell, count = re.subn(
    r"remaining = max\(1, \d+ - \(time\.monotonic\(\) - started\)\)",
    "remaining = max(1, 900 - (time.monotonic() - started))",
    cell,
)
assert count == 1
notebook["cells"][1]["source"] = cell.splitlines(keepends=True)
atomic_write(tracked / "notebook.ipynb", notebook)
subprocess.run(["../../.venv/bin/ruff", "format", str(tracked)], check=True)
(root / "kernel").mkdir()
(root / "upload").mkdir()
for name in ("notebook.ipynb", "kernel-metadata.json"):
    shutil.copy2(tracked / name, root / "kernel" / name)
shutil.copy2(tracked / "dataset-metadata.json", root / "upload/dataset-metadata.json")
with tarfile.open(root / "upload/training.tar.gz", "w:gz", compresslevel=3) as archive:
    for path in sorted((root / "portable").iterdir()):
        archive.add(path, arcname=path.name)
report = preflight(root / "kernel/notebook.ipynb", root / "upload")
assert len(report["layouts"]) == 4 and all(x["passed"] for x in report["layouts"])
atomic_write(root / "preflight.json", report)
launcher = Path("outputs/kaggle/v8-r-main-export-launch.local.py").read_text()
start = launcher.index("MODES = {")
end = launcher.index("assert JOB in MODES")
launcher = launcher[:start] + """MODES = {
    'v8-r-main-common-s2-01': ('main-common-smoke', 900, None),
}
""" + launcher[end:]
launcher = launcher.replace(
    "v8 R0 main selected-checkpoint export; highest eligible quota plus3h reserve; private, preflight4 PASS; full export requires verified smoke.",
    "v8 R0 main selected-checkpoint common heldout smoke2; highest eligible quota plus3h reserve; private, preflight4 PASS; no dev/public data."
)
compile(launcher, "common-launch", "exec")
target = Path("outputs/kaggle/v8-r-main-common-launch.local.py")
assert not target.exists()
target.write_text(launcher)
print(json.dumps(dict(job=job, preflight_layouts=4, smoke_samples=2, budget=900, model_loaded=False)))
