import sys,json,time
from pathlib import Path
sys.path.insert(0,'scripts')
import c_synth_intake as c
from validate_synth import worker
from synthlib import SPECS
root=Path('/Users/bao/Documents/ChatGPT/zaic')
sys.path.insert(0,str(root/'src')); sys.path.insert(0,str(root/'scripts'))
import v23_synth_intake as a
batch=sys.argv[1]
entry=next(b for b in json.loads((c.BASE/'C2A.json').read_text())['synth_batches'] if b['batch']==batch)
rows,hold,_=a.check_entry(entry,root)
a.check_text_duplicates(rows,set()); a.check_text_duplicates(hold,set())
assert not {a.text_key(r) for r in rows}&{a.text_key(r) for r in hold}
assert not {r['parent_id'] for r in rows}&{r['parent_id'] for r in hold}
started=time.perf_counter()
for r in rows+hold:
 result=worker((r,'trainer'))
 assert result['pass'],(r['id'],result)
 a.row_contract(r,SPECS)
assert len({r['id'] for r in rows+hold})==len(rows+hold)
report={'time':c.now(),'batch':batch,'training_rows':len(rows),'hold_rows':len(hold),'trainer_replay':'PASS','A_entry_and_row_contract':'PASS','normalized_text_and_parent_split':'PASS','seconds':time.perf_counter()-started,'sha256':entry['sha256']}
c.save(c.BASE/'C'/f'c13-{batch}-delivery-verification.json',report)
print(json.dumps(report))
