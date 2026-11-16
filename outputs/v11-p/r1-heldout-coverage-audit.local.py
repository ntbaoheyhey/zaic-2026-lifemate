import collections,hashlib,importlib.util,json,sys
from pathlib import Path
sys.path[:0]=['src','scripts']
from lifemate.data import make_input,read_jsonl,tools_from_catalog
from lifemate.run_io import atomic_json
module_path=Path('.worktrees/train/src/lifemate/tool_filter.py')
spec=importlib.util.spec_from_file_location('lifemate._r_tool_filter',module_path)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
root=Path('../../../Downloads/train+public_test')
bank=Path('outputs/v11-r1-tool-filter-cpu-01')
frozen=json.loads((bank/'frozen.json').read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert all(sha(p)==v for p,v in frozen['input_sha256'].items())
ids=json.loads(Path('outputs/v8-r-agent-heldout-150-01/manifest.json').read_text())['ids']
catalog=tools_from_catalog(root,'train');model=mod.ToolSetPredictor.load(bank,catalog)
assert not set(ids)&{r['id'] for r in model.examples}
rows={r['id']:r for r in read_jsonl(root/'train/train.jsonl') if r['id'] in ids}
details=[];missed=collections.Counter();kind=collections.Counter();gold_count=covered_count=0
for sid in ids:
 row=rows[sid];item=make_input(row,'train')
 initial=json.loads((root/'train/train_environment'/sid/'state.json').read_text())
 pred=model.predict_names(item,initial,'clf',source_id=sid)
 gold={c['name'] for c in row['label']['tool_calls']}
 missing=gold-pred;gold_count+=len(gold);covered_count+=len(gold&pred)
 missed.update(missing);kind.update(catalog[n].get('kind','unknown') for n in missing)
 if missing:details.append({'id':sid,'missing':sorted(missing),'gold_tool_count':len(gold),'selected_tool_count':len(pred),'unavailable_gold':sorted(gold-mod.available_tools(item,catalog))})
result={'samples':len(ids),'partition':'train-heldout150','frozen_policy':{'method':'clf','m':24},'gold_tool_instances':gold_count,'covered_tool_instances':covered_count,'recall':covered_count/gold_count,'affected_samples':len(details),'omitted_by_tool':dict(missed),'omitted_by_kind':dict(kind),'details':details,'source_sha256':{'tool_filter.py':sha(module_path),'frozen.json':sha(bank/'frozen.json'),'bank.json':sha(bank/'bank.json'),'classifier.npz':sha(bank/'classifier.npz')},'LLM_loaded':False,'ToolEnv_created':False,'thresholds_changed':False,'limitation':'Frozen CPU classifier coverage only; no live-agent score, latency or retraining. All writes belong to P.'}
assert result['gold_tool_instances']==421 and result['covered_tool_instances']==410
out=Path('outputs/v11-p/r1-heldout-coverage-audit-01.json');assert not out.exists();atomic_json(out,result)
print(json.dumps({k:v for k,v in result.items() if k not in ['details','source_sha256']}))
