import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[2]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
paths=['outputs/handoff/v22/C/v27C-c720-diagnosis-v28.json','outputs/handoff/v22/C/v27C-w2-c720-supplement-v28.json','outputs/handoff/v22/C/v27C-c720-full-parity-v279.json']
out=root/'work/v27/c720-timing-decision-v28.json'
assert not out.exists()
out.write_text(json.dumps({'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'decision':'CONTINUE_C720','user_answer':'Tiếp tục c720 (khuyến nghị)',
    'authority':'Explicit current-chat answer to v28 W1.6 timing choice',
    'p50_exact':632,'permitted_prefix_differences':2,'notebook_exact':317,'timeouts_at_50s':4,'T4_over_27_5s':66,
    'p30_hard_kills':0,'p30_worker_restarts':0,'p30_unexplained':0,
    'numeric_timing_gate_pass':False,'timing_exception_user_approved':True,
    'source_change_approved':False,'evidence':{p:sha(root/p) for p in paths}},ensure_ascii=False,indent=2)+'\n')
print('Recorded explicit c720 timing acceptance; shipped source remains frozen.')
