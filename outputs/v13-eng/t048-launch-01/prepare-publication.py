"""Prepare account-scoped publication with the exact T048 review gate."""
import ast
from pathlib import Path

root = Path('outputs/v13-eng/t048-launch-01')
parent = Path('outputs/v13-eng/t044-launch-01')
for name in ('quota.py', 'inventory.py', 'stage-publication.py', 'launch.py', 'push.py', 'share-one.py', 'check-dataset.py', 'cleanup-upload.py', 'record-launch.py', 'record-terminal.py', 'source-access.py'):
    code = (parent / name).read_text()
    code = code.replace('t044-launch-01', 't048-launch-01').replace('t044-cpu-03', 't048-cpu-02')
    code = code.replace('v13-eng-t044-fullmodel-01', 'v13-eng-t048-generated-01')
    code = code.replace('T-044', 'T-048').replace('T044', 'T048')
    if name == 'launch.py':
        code = code.replace("ticket['parent_ticket']=='T-043'", "ticket['parent_ticket']=='T-044'")
        code = code.replace("report['sources']", "report['source_pins']")
        code = code.replace("best=max(quotas,key=lambda r:r['remaining']);", "claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']\nbusy={c['account'] for c in claims if c['status'] in ('claimed','running','unavailable')}\nbest=max((q for q in quotas if q['account'] not in busy),key=lambda r:r['remaining']);")
        code = code.replace('hours=2)', 'hours=3)').replace("'gpu_hours_estimate':2", "'gpu_hours_estimate':3").replace("best['remaining']>=2", "best['remaining']>=3")
        code = code.replace('paired full-model default/strict synthetic9000 continuation.', 'paired generated-runtime full-model default/strict synthetic9000 continuation.')
    if name == 'share-one.py':
        code = code.replace('import datetime,json,os,sys', 'import copy,datetime,json,os,sys')
        old = "members.append({'group':{'id':GROUP}});body={'resourceId':resource,'policy':{'bindings':[{'role':EDITOR,'members':members}]}};"
        new = "members.append({'group':{'id':GROUP}});bindings=copy.deepcopy([b for b in before.get('bindings',[]) if b['role']!=EDITOR]);bindings.append({'role':EDITOR,'members':members});body={'resourceId':resource,'policy':{'bindings':bindings}};"
        assert old in code
        code = code.replace(old, new)
    if name == 'record-launch.py':
        code = code.replace('18filecollector', '29filecollector')
    ast.parse(code)
    with (root / name).open('x') as stream:
        stream.write(code)
print('Eleven prospective publication scripts prepared; launch remains gated')
