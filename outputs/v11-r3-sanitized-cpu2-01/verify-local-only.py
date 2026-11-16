import copy,json,sys
from pathlib import Path
from lifemate.data import load_runtime,read_jsonl
from lifemate.run_io import atomic_json,timestamp
base=Path(sys.argv[1]);root=base/'payload/data'
runtime=load_runtime(root,'train')
gold=json.loads((base/'local-reference.json').read_text())
observed=[]
for r in gold:
    env=runtime.ToolEnv('train',r['id'],root=root)
    expected=copy.deepcopy(env.get_state());expected.update(r['final'])
    for call in r['calls']:env.call(call['name'],call.get('arguments',{}))
    assert env.get_tool_calls()==r['calls']
    assert env.get_state_hash()==runtime.state_hash(expected)
    observed.append({'id':r['id'],'calls':len(r['calls']),'hash_valid':True})
atomic_json(base/'replay-report.json',{'created_at':timestamp(),'samples':observed,'runtime':'copied payload only','local_reference_not_in_payload':True})
