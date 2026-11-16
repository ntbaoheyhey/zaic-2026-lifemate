"""Retain only the reviewed share function, excluding obsolete launcher imports."""
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[2]
original = root / '.worktrees/ship/work/v24b/kaggle_common.py'
raw = original.read_text()
node = next(n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
header = '''"""Exact historical private group-sharing function with current imports."""
import copy
from datetime import datetime
from zoneinfo import ZoneInfo
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
from share_records import metadata, principals
from lifemate.run_io import atomic_json
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
'''
target = root / 'work/v27/c720_sharing_v279.py'
assert not target.exists()
target.write_text(header + ast.get_source_segment(raw, node) + '\n')
copied = next(n for n in ast.parse(target.read_text()).body if isinstance(n, ast.FunctionDef))
assert ast.dump(copied, include_attributes=False) == ast.dump(node, include_attributes=False)
print('Exact sharing function isolated; no provider request executed.')
