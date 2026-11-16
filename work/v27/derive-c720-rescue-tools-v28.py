"""Adapt operational paths only; preserve the qualified model/runtime bytes."""
import hashlib
import json
import py_compile
from pathlib import Path
root = Path(__file__).resolve().parents[2]
work = root/'work/v27'
rows = []
def derive(old, new, replacements):
    s = (work/old).read_text()
    for a,b in replacements:
        assert a in s, (old,a)
        s = s.replace(a,b)
    p=work/new
    assert not p.exists()
    p.write_text(s)
    py_compile.compile(str(p),doraise=True)
    rows.append({'original':old,'derived':new,'replacements':replacements,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
common=[("['lanes']['A']","['lanes']['M']"),('c720-parity-plans-v279.json','c720-rescue-plans-v28.json'),('c720-dependency-access-v279','c720-rescue-access-v28')]
derive('launch-c720-parity-v279.py','launch-c720-rescue-v28.py',common+[
    ('outputs/release/v27-g1d-c720/qualification-v279','outputs/release/v27-g1d-c720/qualification-rescue-v28'),
    ("work/'source/release.json'","root/'outputs/release/v27-g1d-c720/qualification-v279/source/release.json'"),
    ('2026-11-16T12:30:00+07:00','2026-11-16T14:30:00+07:00'),
    ('USER-APPROVED v27.9 sectionT c720 qualification','USER-APPROVED v28 W1.0 preregistered infrastructure rescue'),
    ("job,account=item['job'],item['account']","job,account=item['job'],item['account']\nassert now() < datetime.fromisoformat('2026-11-16T11:30:00+07:00')")])
derive('checker/c720-launch-v279.py','checker/c720-rescue-launch-v28.py',common+[
    ('qualification-v279/receipt.json','qualification-rescue-v28/receipt.json')])
derive('c720-dependency-access-v279.py','c720-rescue-access-v28.py',[
    ("['lanes']['A']","['lanes']['M']"),("'qualification-v279'","'qualification-rescue-v28'"),
    ('c720-dependency-access-v279','c720-rescue-access-v28')])
derive('checker/c720-access-v279.py','checker/c720-rescue-access-v28.py',[
    ("['lanes']['A']","['lanes']['M']"),("'qualification-v279'","'qualification-rescue-v28'"),
    ('c720-dependency-access-v279','c720-rescue-access-v28')])
oldset="{'v27b-c720-p50-p0-01', 'v27b-c720-p50-p1-01', 'v27b-c720-p30-p0-01', 'v27b-c720-p30-p1-01', 'v27b-c720-notebook-p0-01'}"
newset=oldset[:-1]+", 'v27b-c720-p50-p0-02', 'v27b-c720-p50-p1-02', 'v27b-c720-notebook-p0-02'}"
derive('collect-c720-v279.py','collect-c720-v28.py',[
    (oldset,newset),("['lanes']['A']","['lanes']['M']"),
    ("review = load(root / 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json')","review = load(root / ('outputs/handoff/v22/C/v27C-c720-rescue-plans-v28.json' if job.endswith('-02') else 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json'))")])
derive('checker/c720-qualification-v279.py','checker/c720-qualification-v28.py',[
    (oldset,newset),
    ("review_path = root / 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json'","review_path = root / ('outputs/handoff/v22/C/v27C-c720-rescue-plans-v28.json' if job.endswith('-02') else 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json')"),
    ("sha(work / 'receipt.json')","sha(root / 'outputs/release/v27-g1d-c720/qualification-rescue-v28/receipt.json') if job.endswith('-02') else review['preparation_receipt_sha256'] == sha(work / 'receipt.json')")])
(work/'c720-tools-derived-v28.json').write_text(json.dumps(rows,indent=2)+'\n')
print(json.dumps({'operational_tools':len(rows),'runtime_changed':False}))
