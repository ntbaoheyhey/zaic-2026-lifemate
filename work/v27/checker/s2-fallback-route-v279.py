"""Independently check the explicit S3 rejection route, preserving all S2 gates."""
import ast
import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
work = repo / 'work/v27'
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
target = bus / 'C/v27C-S2-fallback-route-v279.json'
assert not target.exists()
original = (work / 'build-s2-final-v279.py').read_text()
modified = (work / 'build-s2-fallback-v279.py').read_text()
tree = ast.parse(modified)
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'fallback_route')
start = modified.index('def fallback_route():')
end = modified.index('fallback = fallback_route()') + len('fallback = fallback_route()')
old_start = original.index('s3_review = load(')
old_end = original.index("assert not (root / 'outputs/handoff/mac-model.lockdir')")
restored = modified[:start] + original[old_start:old_end].rstrip() + modified[end:]
restored = restored.replace("'status': 'BUILDING_SEALED_S2', 'fallback_route': fallback,", "'status': 'BUILDING_SEALED_S2',")
assert restored == original, 'Only the S3 prerequisite and recorded route may change'
review = load(bus / 'C/v27C-S2-seal-v279.json')
assert review['verdict'] == 'GO' and review['separate_checker']
assert review['release_sha256'] == sha(repo / 'outputs/release/v26-s2-pre/context-v279/release.json')
namespace = {'root': repo, 'review': review, 'load': load, 'sha': sha}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(work / 'build-s2-fallback-v279.py'), 'exec'), namespace)
route = namespace['fallback_route']()
assert route['S3']['verdict'] == 'NO-GO' and route['S2']['verdict'] == 'GO'
rejections = []
cases = [('S3', 'verdict', 'GO'), ('S2', 'verdict', 'NO-GO'),
         ('S3', 'separate_checker', False), ('S2', 'separate_checker', False),
         ('S3', 'parity_sha256', 'changed'), ('S2', 'parity_sha256', 'changed'),
         ('S3', 'preparation_receipt_sha256', 'changed'),
         ('S2', 'qualified_release_sha256', 'changed'), ('S2', 'timing_ship_gate_pass', False),
         ('S2', 'p50_identical', 633), ('S2', 'p30_unexpected', 1),
         ('S2', 'notebook_identical', 316), ('S2', 'timeouts_at_50s', 2), ('S2', 'T4_over_27_5s', 71)]
for kind, key, value in cases:
    def altered(path):
        result = copy.deepcopy(load(path))
        if Path(path).name == f'v27C-{kind}-full-parity-v278.json':
            result[key] = value
        return result
    namespace['load'] = altered
    try:
        namespace['fallback_route']()
    except AssertionError:
        rejections.append(f'{kind}:{key}')
    else:
        raise AssertionError(f'Failed to reject {kind}:{key}')
namespace['load'] = load
assert namespace['fallback_route']() == route
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
          'scope': 'S2 build routing preparation only: S3 independently rejected; all S2 seal, source, disk, calendar and idle-Docker guards unchanged.',
          'original_script_sha256': sha(work / 'build-s2-final-v279.py'),
          'script_sha256': sha(work / 'build-s2-fallback-v279.py'), 'route': route,
          'seal_checker_sha256': sha(bus / 'C/v27C-S2-seal-v279.json'),
          'negative_checks': rejections, 'all_other_build_bytes_unchanged': True,
          'separate_checker': True, 'image_approved': False, 'ship_approved': False}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
