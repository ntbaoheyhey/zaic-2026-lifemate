import collections,hashlib,importlib.util,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from autopilot_state import now,atomic_write
from lifemate.data import make_input,read_jsonl,tools_from_catalog
from p11_fewshot_policy import PolicyBank
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=Path('outputs/v11-p/research24-clf-demo-rerank-01.json');audit=json.loads(source.read_text());assert audit['decision']=='reject-CPU-no-model'
module=Path('.worktrees/train/src/lifemate/tool_filter.py');assert sha(module)==audit['source_hashes'][str(module)]
spec=importlib.util.spec_from_file_location('lifemate._r_tool_filter',module);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
root=Path('../../../Downloads/train+public_test');catalog=tools_from_catalog(root,'train');predictor=mod.ToolSetPredictor.load('outputs/v11-r1-tool-filter-cpu-01',catalog)
rows={r['id']:r for r in read_jsonl(root/'train/train.jsonl')};transcripts=json.loads(Path('outputs/p4-train-asr-01/transcripts.json').read_text())
bank=PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='quota',calibration='outputs/v11-p/quota-calibration-01.policy.json');examples={r['id']:r for r in bank.examples}
stats={mode:collections.Counter() for mode in ['gold','audio']};cases=[]
for entry in audit['details']:
    row=rows[entry['id']];mode=entry['mode'];wanted={c['name'] for c in row['label']['tool_calls']}
    sets={arm:{n for sid in entry['arms'][arm]['ids'] for n in examples[sid]['tool_names']} for arm in ['quota','guided']}
    lost=wanted&(sets['quota']-sets['guided']);gained=wanted&(sets['guided']-sets['quota'])
    st=stats[mode];st['changed_selection_queries']+=entry['selection_changed'];st['lost_covered_instances']+=len(lost);st['gained_covered_instances']+=len(gained)
    if not lost:continue
    initial_path=root/'train/train_environment'/row['id']/'state.json';assert sha(initial_path)==audit['initial_environment_hashes'][row['id']]
    item=make_input(row,'train',transcripts if mode=='audio' else None);pred=predictor.predict_names(item,json.loads(initial_path.read_text()),'clf',source_id=row['id'])
    st['loss_queries']+=1;st['lost_but_predicted']+=len(lost&pred);st['lost_and_not_predicted']+=len(lost-pred)
    cases.append({'id':row['id'],'mode':mode,'lost_tools':sorted(lost),'gained_tools':sorted(gained),'lost_but_predicted':sorted(lost&pred),'lost_not_predicted':sorted(lost-pred)})
for mode,s in stats.items():assert s['gained_covered_instances']-s['lost_covered_instances']==audit['stats']['guided'][mode]['covered_names']-audit['stats']['quota'][mode]['covered_names']
report={'time':now(),'source_report':str(source),'source_sha256':sha(source),'script_sha256':sha(__file__),'stats':stats,'cases':cases,'limitation':'Descriptive attribution of already-failed frozen arm; no rule or gate adjustment, no model score.'}
out=Path('outputs/v11-p/research24-loss-attribution-01.json');assert not out.exists();atomic_write(out,report);print(json.dumps(stats))
