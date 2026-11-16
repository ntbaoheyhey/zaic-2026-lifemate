import collections,hashlib,importlib.util,json,sys,time
from pathlib import Path
sys.path[:0]=['src','scripts']
from transformers import AutoTokenizer
from autopilot_state import atomic_write,now
from diagnose_v10 import selected
from lifemate.data import make_input,tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages
from p11_fewshot_policy import PolicyBank
from render_fewshot_training import CaptureBackend

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
plan_path=Path('research/lifemate/v11-p-research24-plan.json');plan=json.loads(plan_path.read_text());pin=plan['policy_pins']
out=Path('outputs/v11-p/research24-clf-demo-rerank-01.json');assert not out.exists()
module_path=Path(pin['tool_filter_source']);assert sha(module_path)==pin['tool_filter_sha256']
spec=importlib.util.spec_from_file_location('lifemate._r_tool_filter',module_path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
root=Path('../../../Downloads/train+public_test');rows=selected(root,'train-heldout');catalog=tools_from_catalog(root,'train')
bankpath=Path(pin['classifier_directory']);assert sha(bankpath/'frozen.json')==pin['frozen_sha256']
config=json.loads((bankpath/'frozen.json').read_text());assert all(sha(p)==v for p,v in config['input_sha256'].items())
predictor=mod.ToolSetPredictor.load(bankpath,catalog);assert predictor.config['per_method']['clf']['m']==24
class GuidedBank(PolicyBank):
    def candidates(self,item,allowed_tools,source_id):
        original=super().candidates(item,allowed_tools,source_id)
        if not original:return []
        result=[original[0]]+sorted(original[1:],key=lambda row:bool(set(row['tool_names'])-self.predicted))
        assert result[0]==original[0] and len(result)==len(original)
        assert {r['id'] for r in result}=={r['id'] for r in original}
        self.changed_candidate_order=[r['id'] for r in result]!=[r['id'] for r in original]
        return result
banks={'quota':PolicyBank('outputs/e5-fewshot-bank-v4-02',policy='quota',calibration=pin['quota_calibration']),'guided':GuidedBank('outputs/e5-fewshot-bank-v4-02',policy='quota',calibration=pin['quota_calibration'])}
assert banks['quota'].empty_threshold is None and banks['guided'].empty_threshold is None
rowids={r['id'] for r in rows};assert len(rowids)==150
assert not rowids&{r['id'] for r in predictor.examples}
examples={r['id']:r for r in banks['quota'].examples};assert not rowids&set(examples)
prior_path=Path('outputs/v11-p/research19-anchor-risk-01.json');prior={(r['id'],r['mode']):r for r in json.loads(prior_path.read_text())['details']};assert len(prior)==299
cache=Path('outputs/p4-train-asr-01/transcripts.json');assert sha(cache)=='4d0e3d55c6b7e7d0243f340918a7f453a818e8938074896ffd6268926c90c41e'
transcripts=json.loads(cache.read_text());tok=AutoTokenizer.from_pretrained('models/v10-d-main-4bit',local_files_only=True)
stats={arm:{mode:collections.Counter() for mode in ['gold','audio']} for arm in banks};details=[];initial_hashes={};start=time.monotonic()
for index,row in enumerate(rows,1):
    state_path=root/'train/train_environment'/row['id']/'state.json';initial=json.loads(state_path.read_text());initial_hashes[row['id']]=sha(state_path)
    for mode in ['gold','audio']:
        if (row['id'],mode) not in prior:continue
        item=make_input(row,'train',transcripts if mode=='audio' else None)
        allowed=mod.available_tools(item,catalog)
        predicted=predictor.predict_names(item,initial,'clf',source_id=row['id'])
        banks['guided'].predicted=predicted
        tools=[{'type':'function','function':{k:catalog[n][k] for k in ('name','description','parameters','returns') if k in catalog[n]}} for n in sorted(allowed)]
        messages=build_messages(item);arms={}
        for arm,bank in banks.items():
            capture=CaptureBackend(tok);wrapper=FewShotBackend(capture,bank,item,source_id=row['id'],token_budget=2048)
            wrapper.complete(messages,256,time.monotonic()+60,tools)
            turn=wrapper.turns[0];ids=turn['source_ids'];assert row['id'] not in ids and turn['additional_tokens']<=2048 and len(ids)<=3
            if arm=='quota':assert ids==prior[row['id'],mode]['arms']['quota']['ids']
            arms[arm]={'ids':ids,'additional_tokens':turn['additional_tokens'],'prompt_tokens':turn['prompt_tokens']}
        # Labels enter only after selection/rendering; never passed to selector.
        wanted={c['name'] for c in row['label']['tool_calls']}
        for arm,v in arms.items():
            names={n for rid in v['ids'] for n in examples[rid]['tool_names']}
            values={'covered_names':len(names&wanted),'extra_names':len(names-wanted),'empty_demos':sum(not examples[rid]['actual_calls'] for rid in v['ids']),'zero_coverage_nonempty_query':int(bool(wanted) and not(names&wanted)),'all_wanted_covered_nonempty_query':int(bool(wanted) and wanted<=names)}
            v.update(values);stats[arm][mode].update(values);stats[arm][mode]['samples']+=1;stats[arm][mode]['wanted_names']+=len(wanted)
        details.append({'id':row['id'],'mode':mode,'predicted_count':len(predicted),'schema_tool_count':len(allowed),'candidate_order_changed':banks['guided'].changed_candidate_order,'selection_changed':arms['quota']['ids']!=arms['guided']['ids'],'arms':arms})
    if index%30==0:print(json.dumps({'sources':index,'cases':len(details)}),flush=True)
assert len(details)==299 and sha(module_path)==pin['tool_filter_sha256']
gates={}
for mode in ['gold','audio']:
    control,candidate=stats['quota'][mode],stats['guided'][mode]
    gates[mode]={'coverage_no_loss':candidate['covered_names']>=control['covered_names'],'extra_names_lower':candidate['extra_names']<control['extra_names'],'empty_no_more_than_plus2':candidate['empty_demos']<=control['empty_demos']+2}
passed=all(all(v.values()) for v in gates.values())
report={'time':now(),'plan':str(plan_path),'plan_sha256':sha(plan_path),'script_sha256':sha(__file__),'stats':stats,'gates':gates,'decision':'queue-after-existing-arms' if passed else 'reject-CPU-no-model','cases':len(details),'quota_selections_reproduced':len(details),'schema_filter_used':False,'model_loaded':False,'ToolEnv_created':False,'classifier_trained':False,'thresholds_changed':False,'elapsed_seconds':time.monotonic()-start,'initial_environment_hashes':initial_hashes,'source_hashes':{str(p):sha(p) for p in [module_path,bankpath/'bank.json',bankpath/'frozen.json',bankpath/'classifier.npz',prior_path,cache]},'details':details,'limitations':plan['limitations']}
atomic_write(out,report)
print(json.dumps({k:v for k,v in report.items() if k not in ['details','initial_environment_hashes','source_hashes']},ensure_ascii=False),flush=True)
