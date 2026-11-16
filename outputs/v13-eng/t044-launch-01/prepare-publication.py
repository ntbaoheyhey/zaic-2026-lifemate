"""Prepare prospective account-scoped publication scripts without remote actions."""
import ast
from pathlib import Path

root = Path('outputs/v13-eng/t044-launch-01')
parent = Path('outputs/v13-eng/t043-launch-01')
for name in ('quota.py', 'inventory.py', 'stage-publication.py', 'launch.py', 'push.py',
             'share-one.py', 'check-dataset.py', 'cleanup-upload.py', 'record-launch.py'):
    code = (parent / name).read_text()
    code = code.replace('t043-launch-01', 't044-launch-01').replace('t043-cpu-01', 't044-cpu-03')
    code = code.replace('v13-eng-t043-triton-01', 'v13-eng-t044-fullmodel-01')
    code = code.replace('T-043', 'T-044').replace('T043', 'T044')
    if name == 'launch.py':
        code = code.replace("report=json.loads(Path(ticket['cpu_preparation']['report']).read_text())", "report=json.loads(Path('outputs/v13-eng/t044-cpu-03/freeze.json').read_text())")
        code = code.replace("assert ticket['parent_ticket']=='T-042' and report['runtime_installed_or_imported'] is False", "assert ticket['parent_ticket']=='T-043' and report['launch_approved'] is False")
        code = code.replace("for path,digest in report['evidence_pins'].items():assert sha(Path(ticket['cpu_preparation']['report']).parent/path)==digest,path", "for path,digest in report['sources'].items():assert sha(path)==digest,path")
        code = code.replace("best['remaining']>=1", "best['remaining']>=2")
        code = code.replace('datetime.timedelta(hours=1)', 'datetime.timedelta(hours=2)')
        code = code.replace("'gpu_hours_estimate':1", "'gpu_hours_estimate':2")
        code = code.replace('Exact ARCH approved T044 fixed synthetic efficient-SDPA component; no model/data/targets/training.',
                            'Exact ARCH approved T044 paired full-model default/strict synthetic9000 continuation. Only synthetic inputs and code uploaded.')
    if name == 'record-launch.py':
        code = code.replace("'model_or_targets': False", "'real_task_targets': False, 'full_model_worker_loading': True")
        code = code.replace('10filecollector', '18filecollector')
    ast.parse(code)
    with (root / name).open('x') as stream:
        stream.write(code)
print('Nine prospective publication scripts prepared; execution still gated')
