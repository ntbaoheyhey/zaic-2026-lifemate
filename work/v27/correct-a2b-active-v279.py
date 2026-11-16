"""Correct only A2B's active shipping plan; preserve model selections and history."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo / 'src'))
from lifemate.run_io import atomic_json

bus = repo / 'outputs/handoff/v22'
path = bus / 'A2B.json'
data = json.loads(path.read_text())
untouched = {k: v for k, v in data.items() if k not in {'updated_at', 'v27_shipping_plan'}}
before_sha = hashlib.sha256(path.read_bytes()).hexdigest()
stamp = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat()
assert data.get('final_llm') is None and data.get('final_flags') is None
plan = {
    'version': 'v27.9', 'time': stamp,
    'authority': 'research/lifemate/codex-v27-single.md top v27.9 and section T',
    'primary': 'S3 G1d-first c360', 'second_spare': 'S2-pre F4 CN4',
    'hard_cutoff_fallback': 'Last fully sealed parity-checked C4-GO leader, otherwise S3',
    'replacement_public_threshold': 58.15,
    'rolling_leader_improvement': 0.5,
    'controller_commit': '453ae9f1f3cafd4485cefbbfa2f75db458786f77',
    'public_owner': 'B', 'public_budget_source': 'outputs/handoff/v22/PUBLIC-BUDGET.md',
    'S3_seal_due': '2026-11-16T04:00:00+07:00',
    'S3_handoff_due': '2026-11-16T06:00:00+07:00',
    'S2_pre_seal_due': '2026-11-16T10:00:00+07:00',
    'S2_pre_handoff_due': '2026-11-16T11:00:00+07:00',
    'scoring_ends': '2026-11-16T17:30:00+07:00',
    'model_freeze': '2026-11-16T18:00:00+07:00',
    'tar_target_prebuilt': '2026-11-16T18:30:00+07:00',
    'tar_target_new_build': '2026-11-16T21:30:00+07:00',
    'hard_tar_deadline': '2026-11-16T22:00:00+07:00',
    'build_cutoff': '2026-11-16T22:00:00+07:00',
    'ship_timing': {'timeouts50_max': 1, 't4_slow_max': 70},
    'final_selection_written': False,
    'portal_container_logs_available': False,
    'sealed_image_K5_K5b_required': True,
}
data.update(updated_at=stamp, v27_shipping_plan=plan)
assert untouched == {k: v for k, v in data.items() if k not in {'updated_at', 'v27_shipping_plan'}}
target = repo / 'work/v27/a2b-active-v279-correction.json'
assert not target.exists()
atomic_json(path, data)
atomic_json(target, {'time': stamp, 'status': 'PRODUCED',
                    'before_sha256': before_sha,
                    'after_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                    'changed_fields': ['updated_at', 'v27_shipping_plan'],
                    'untouched_fields_sha256': hashlib.sha256(json.dumps(untouched, sort_keys=True).encode()).hexdigest(),
                    'final_llm': None, 'best_llm_now_unchanged': True,
                    'ship_approved': False})
print(json.dumps({'status': 'ACTIVE_SHIPPING_PLAN_CORRECTED', 'final_llm': None, 'public_owner': 'B'}))
