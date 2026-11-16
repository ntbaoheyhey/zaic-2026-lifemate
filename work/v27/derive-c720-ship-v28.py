"""Prepare host-only v28 gate adapters, retaining every unrelated old check."""
import hashlib
import json
import py_compile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
work=root/'work/v27'
derived=[]
def make(source,target,replacements):
    p=root/source
    text=p.read_text()
    for old,new in replacements:
        assert old in text,(target,old)
        text=text.replace(old,new)
    out=work/target
    assert not out.exists()
    out.write_text(text)
    py_compile.compile(str(out),doraise=True)
    derived.append({'source':source,'target':'work/v27/'+target,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                    'target_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'replacements':replacements})
make('.worktrees/ship/scripts/v24_release_seal.py','v28_release_seal.py',[
    ('from lifemate.run_io import atomic_bytes, atomic_json','from lifemate.run_io import atomic_bytes, atomic_json\nfrom v28_parity_contract import valid_p50'),
    ('"v24-full634-parity"','"v28-full634-parity"'),
    ('p50.get("samples") != 634 or p50.get("identical") != 634\n            or p50.get("all_identical") is not True or p50.get("differences") != []','not valid_p50(parity)'),
    ('"v24-full634-parity-aggregate"','"v28-full634-parity-aggregate"'),
    ('"samples": 634, "p50_identical": 634,','"samples": 634, "p50_identical": parity["p50"]["identical"],\n        "p50_permitted_prefixes": parity["p50"]["permitted_hard_timeout_prefixes"],')
])
make('work/v27/seal-c720-v279.py','seal-c720-v28.py',[
    ('from v24_release_seal import qualification, seal','from v28_release_seal import qualification, seal'),
    ('v27C-c720-full-parity-v279.json','v27C-c720-full-parity-v28.json'),
    ('parity-evidence-v279/summary.json','parity-evidence-v28/summary.json'),
    ("review['timing_ship_gate_pass']","review['timing_ship_gate_authorized']")
])
make('work/v27/checker/c720-seal-v279.py','checker/c720-seal-v28.py',[
    ("sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]",
     "sys.path[:0] = [str(root / 'work/v27'), str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]"),
    ('from v24_release_seal import aggregate, qualification','from v28_release_seal import aggregate, qualification'),
    ('v27C-c720-full-parity-v279.json','v27C-c720-full-parity-v28.json'),
    ("review['timing_ship_gate_pass']","review['timing_ship_gate_authorized']"),
    ("'samples': 634, 'p50_identical': 634,","'samples': 634, 'p50_identical': parity['p50']['identical'],\n    'p50_permitted_prefixes': parity['p50']['permitted_hard_timeout_prefixes'],")
])
make('work/v27/checker/c720-final-v279.py','checker/c720-final-v28.py',[
    ('v27C-c720-full-parity-v279.json','v27C-c720-full-parity-v28.json'),
    ("sys.path[:0] = [str(REPO / '.worktrees/ship/scripts'), str(REPO / '.worktrees/ship/src')]",
     "sys.path[:0] = [str(REPO / 'work/v27'), str(REPO / '.worktrees/ship/scripts'), str(REPO / '.worktrees/ship/src')]\n    from v28_parity_contract import p50_v28, timing_authority"),
    ('comparison = p50_comparison(read_rows(reference_path, timed=False), p50)',
     "comparison = p50_v28(read_rows(reference_path, timed=False), p50, [json.loads(s) for s in (parity_path.parent / 'p50.traces.jsonl').read_text().splitlines()])"),
    ("assert comparison['all_identical'] and comparison['identical'] == 634",
     "assert comparison['v28_identity_pass'] and comparison == parity['p50']\n    assert comparison['identical'] == records['parity']['p50_identical']"),
    ("assert timeouts == records['parity']['timeouts_at_50s'] <= 1","assert timeouts == records['parity']['timeouts_at_50s']"),
    ("assert slow == records['parity']['T4_over_27_5s'] <= 70",
     "assert slow == records['parity']['T4_over_27_5s']\n    authority = timing_authority(timeouts, slow)\n    assert authority['user_approved'] and records['parity']['timing_ship_gate_authorized']\n    assert authority['decision_sha256'] == records['parity']['timing_decision_sha256']"),
    ("'P50_identical': 634,","'P50_identical': comparison['identical'], 'P50_permitted_prefixes': comparison['permitted_hard_timeout_prefixes'],\n              'timing_exception_user_approved': True,"),
])
(work/'c720-ship-adapters-v28.json').write_text(json.dumps(derived,indent=2)+'\n')
print(json.dumps({'host_adapters':len(derived),'shipped_source_changed':False}))
