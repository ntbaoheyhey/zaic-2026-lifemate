"""Independent validation of ENG frozen negative records, without ENG imports."""
import copy
import hashlib
import json
from pathlib import Path
import sys

BASE=Path('outputs/v13-eng/t053-cpu-01')
OUT=Path(__file__).resolve().parent
sys.path.insert(0,'outputs/v13-arch/t053-collector-01')
import native_records
import lazy_records
import ownership_records
import mapping_records

rows=[]
def check(label, call):
    try:
        call()
    except (ValueError, KeyError, IndexError, TypeError) as error:
        rows.append({'case':label,'refused':True,'error':str(error)})
    else:
        rows.append({'case':label,'refused':False})

def native(record, expected):
    return native_records.inspect(record, expected_loads=len(expected['loads']), expected_retained=len(expected['retained']), expected_mappings=len(expected['mappings']))

def lazy(record, expected):
    return lazy_records.inspect(record, expected_events=len(expected['events']), expected_attempts=len(expected['attempts']), expected_repeats=len(expected['repeats']), threaded=True)

for path in sorted(BASE.glob('*/malformed-combined02.json')):
    original=json.loads((path.parent/'joined.json').read_text())
    raw=json.loads((path.parent/'raw.json').read_text())
    malformed=json.loads(path.read_text())
    for kind in ('native','lazy'):
        for row in malformed[kind]:
            check(path.parent.name+'/'+kind+'/'+row['name'],lambda row=row,kind=kind:globals()[kind](row['record'],original[kind]))
    for row in malformed['crossrecord']:
        # Also synchronize the duplicate disposition field to avoid a shallow-only refusal.
        changed=copy.deepcopy(raw)
        changed['dispositions']=row['raw']['dispositions']
        check(path.parent.name+'/ownership/'+row['case'],lambda row=row,changed=changed:ownership_records.inspect(changed,row['raw']))
for path in sorted((BASE/'regressions').glob('*.json')):
    record=json.loads(path.read_text())
    if 'loads' in record:
        expected=json.loads((BASE/'threads02-main-True/joined.json').read_text())['native'];call=lambda:native(record,expected)
    else:
        name='end-hook' if 'fabricated' in path.name else 'threads'
        expected=json.loads((BASE/f'probe03-{name}-True/joined.json').read_text())['lazy'];call=lambda:lazy(record,expected)
    check('regression/'+path.stem,call)
inputs=json.loads((BASE/'mapping-refusals/inputs.json').read_text())
for path in sorted((BASE/'mapping-refusals').glob('*.maps')):
    data=path.read_bytes()
    check('mapping/'+path.stem,lambda:mapping_records.inspect(data,sha256=hashlib.sha256(data).hexdigest(),native={'accepted':True,'loads':inputs['loads']},generated_roots=['/cache']))
report={'cases':rows,'count':len(rows),'all_refused':all(r['refused'] for r in rows),'no_eng_imports':True,'scope':'Frozen serialized negative journals; live target evidence remains separate'}
(OUT/'negative-review-final01.json').write_text(json.dumps(report,indent=2)+'\n')
print({k:v for k,v in report.items() if k!='cases'})
print([r for r in rows if not r['refused']])
assert report['all_refused']
