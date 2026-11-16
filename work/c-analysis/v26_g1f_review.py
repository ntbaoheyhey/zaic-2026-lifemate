"""Independently audit exact selected G1f rows; save evidence only."""
import copy
import hashlib
import json
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
MAIN = Path('/Users/bao/Documents/ChatGPT/zaic')
KIT = Path('/Users/bao/Downloads/train+public_test')
H = BASE/'outputs/handoff/v22'
SNAP = BASE/'work/c-analysis/v26A-1df37beb'
sys.path[:0] = [str(SNAP/'scripts'),str(SNAP/'src')]
from v26_g1_private import sources
from v26_g1_data import load_contract, checked_variant, empty_action, serialize, with_date_table
from v26_g1_seeds import content_hash, noise_candidates, list_choice_candidates, user_turns
from v20_train_core import render_trajectory
from lifemate.data import load_runtime, tools_from_catalog, make_input
from transformers import AutoTokenizer

def load(p):
    return json.loads(p.read_text())
def rows(p):
    return [json.loads(line) for line in p.open() if line.strip()]
def sha(p):
    value = hashlib.sha256()
    with p.open('rb') as handle:
        for chunk in iter(lambda:handle.read(1024*1024),b''):
            value.update(chunk)
    return value.hexdigest()
def require(ok,reason):
    if not ok:
        raise ValueError(reason)
def save_new(p,value):
    with p.open('x') as handle:
        json.dump(value,handle,ensure_ascii=False,indent=2)
        handle.write(chr(10))
request = load(H/'A2C.json')['g1f_data_ready']
require(request['time']=='2026-11-15T02:51:24.418883+07:00','request_changed')
require(sha(BASE/request['report'])==request['report_sha256'],'arm_report_changed')
arm_report = load(BASE/request['report'])
pin = request['counts_and_pins']['G1f']
require(arm_report['arms']['G1f']==pin,'arm_pin_mismatch')
folder = BASE/request['path']/'G1f'
for name in ['messages','training']:
    require(sha(folder/(name+'.jsonl'))==pin[name+'_sha256'],'arm_file_changed')
private_path = H/'A/g1/private-v1'
private_report = load(private_path/'private-report.json')
require(sha(private_path/'private-report.json')==request['private_pool_report_sha256'],'private_report_changed')
require(sha(H/'C/v26-g1f-existing-private-sources.json')==request['private_source_index_sha256'],'source_index_changed')
for name,digest in private_report['files_sha256'].items():
    require(sha(private_path/name)==digest,'private_pool_changed')
for name,digest in private_report['runtime_files_sha256'].items():
    require(sha(KIT/name)==digest,'official_runtime_changed')
require(sha(KIT/'public_test/public_test_tools_catalog.json')==private_report['catalog_sha256'],'official_catalog_changed')
require(sha(H/'A/g1/error-table.jsonl')==request['train_error_table_sha256'],'error_table_changed')
error_report = load(H/'C/v26-g1-error-provenance-r2.json')
require(error_report['status']=='PASS','crossfit_error_audit_missing')
require(error_report['outputs_sha256']['error-table.jsonl']==request['train_error_table_sha256'],'wrong_error_audit')
controller,formats = load_contract(MAIN,H/'A/g1/D-formats-v1.json')
require(formats==request['formats']==private_report['formats'],'D_format_mismatch')
data_report = load(H/'A/g1/data-v1/data-report.json')
require(sha(H/'A/g1/data-v1/data-report.json')==arm_report['data_report_sha256'],'train_pool_report_changed')
pools = {}
for kind,poolpin in data_report['pools'].items():
    path = H/'A/g1/data-v1'/kind/'messages.jsonl'
    require(sha(path)==poolpin['messages_sha256'],'train_pool_changed')
    pools[kind] = rows(path)
pools['PRIVATE'] = rows(private_path/'messages.jsonl')
approved = set()
for name in ['v26-g1-rereview-program-r1.json','v26-g1-rereview-train-r2.json']:
    report = load(H/'C'/name)
    require(report['status']=='PASS','prior_exact_receipt_missing')
    approved.update((r['pool'],r['pool_row_index']) for r in report['receipts'])
prior_go = load(H/'C/v26-g1-arms-v1-amended-final-review.json')
require(prior_go['status']=='GO','prior_final_go_missing')
require(arm_report['separate_from_unchanged_arms_report_sha256']==prior_go['arms_report_sha256'],'wrong_prior_arms')
selected = rows(folder/'messages.jsonl')
private_selected = []
covered = 0
counts = Counter()
for line,value in enumerate(selected,1):
    kind,index = value['g1_pool'],value['pool_row_index']
    original = pools[kind][index]
    expected = copy.deepcopy(original)
    expected.update(pool_row_index=index,original_row_id=original['id'],g1_pool=kind)
    expected['id'] = f"v26:{kind}:{original.get('dataset',kind)}:{original['id']}"
    require(value==expected,'selected_row_not_exact_pool_row')
    if kind=='PRIVATE':
        private_selected.append((line,index,original))
        counts['PRIVATE_'+original['kind']]+=1
    else:
        require((kind,index) in approved,'nonprivate_row_not_previously_executed')
        covered += 1
        counts[kind]+=1
require(len(selected)==2600 and covered==2210 and len(private_selected)==390,'coverage_or_count_mismatch')
require(dict(counts)==pin['by_type'],'mix_count_mismatch')
source_map = {fixture['id']:(fixture,provenance) for fixture,provenance in sources(MAIN,load(H/'C2A.json'))}
require(len(source_map)==private_report['source_rows_clean'],'clean_source_count_mismatch')
errors = rows(H/'A/g1/error-table.jsonl')
train_ids = {row['id'] for row in rows(KIT/'train/train.jsonl')}
runtime = load_runtime(KIT,'public_test')
catalog = tools_from_catalog(KIT,'public_test')
failures,receipts,cache = [],[],{}
start = time.monotonic()
with tempfile.TemporaryDirectory(prefix='v26-c-g1f-audit-') as temp:
    stage = Path(temp)
    (stage/'train').mkdir()
    (stage/'train/train_tools_catalog.json').write_bytes((KIT/'public_test/public_test_tools_catalog.json').read_bytes())
    def source_gold(sid):
        if sid in cache:
            return cache[sid]
        fixture,provenance = source_map[sid]
        require(fixture['meta']['environment_stage']=='before_history','fixture_stage_changed')
        statepath = stage/'train/train_environment'/sid/'state.json'
        statepath.parent.mkdir(parents=True,exist_ok=True)
        statepath.write_text(json.dumps(fixture['environment'],ensure_ascii=False))
        env = runtime.ToolEnv('train',sid,root=stage)
        for turn in fixture.get('history',[]):
            if turn['role']!='assistant':
                continue
            actual = []
            for action in turn.get('tool_calls',[]):
                require(env.validate(action['name'],action['arguments'])['ok'],'history_schema_rejected')
                actual.append(copy.deepcopy(env.call(action['name'],action['arguments'])))
            require(actual==turn.get('tool_results',[]),'history_observation_mismatch')
        current = copy.deepcopy(env.get_state())
        current['_meta'] = copy.deepcopy(fixture['environment']['_meta'])
        statepath.write_text(json.dumps(current,ensure_ascii=False))
        env = runtime.ToolEnv('train',sid,root=stage)
        steps = []
        for action in fixture['label']['tool_calls']:
            require(env.validate(action['name'],action['arguments'])['ok'],'gold_schema_rejected')
            steps.append({'action':copy.deepcopy(action),'result':copy.deepcopy(env.call(action['name'],action['arguments']))})
        require(env.get_tool_calls()==fixture['label']['tool_calls'],'gold_call_log_mismatch')
        require([step['result'] for step in steps]==fixture['label']['tool_results'],'gold_observation_mismatch')
        require(env.get_state_hash()==fixture['state_hash_final'],'gold_full_state_hash_mismatch')
        gold_state = copy.deepcopy(env.get_state())
        row = copy.deepcopy(fixture)
        row['label']['final_state'] = copy.deepcopy(gold_state)
        for turn_index,turn in enumerate(user_turns(row)):
            turn['audio'] = f'invented:{sid}:turn:{turn_index}'
        gold = {'id':sid,'item':make_input(row,'train'),'steps':steps}
        cache[sid] = row,gold,gold_state,provenance
        return cache[sid]
    for line,index,value in private_selected:
        try:
            sid = value['parent_id']
            row,gold,gold_state,provenance = source_gold(sid)
            require(value['source_provenance']==provenance,'source_receipt_mapping_mismatch')
            require(value['source_gold_hash']==source_map[sid][0]['state_hash_final'],'source_gold_hash_changed')
            noise = value['noise_provenance']
            error = errors[noise['error_line']-1]
            require(error['source_id'] in train_ids and 'entity_errors' in error['classes'],'invalid_crossfit_donor')
            candidates = noise_candidates(row,catalog,[(noise['error_line'],error)])
            require(noise in candidates,'noise_not_reproducible_from_train_error')
            choices = {c['call_index']:c['gold_selected_ids'] for c in list_choice_candidates(row,gold,catalog)}
            call_index = noise['call_index']
            changed = copy.deepcopy(row)
            for turn in user_turns(changed):
                if turn['audio']==noise['clip']:
                    turn['audio_text']=noise['corrupted_transcript']
            action = copy.deepcopy(row['label']['tool_calls'][call_index])
            if value['kind']=='T1':
                action['arguments'][noise['field']] = controller.shorten_search_text(noise['corrupted_query'])
                require(action!=row['label']['tool_calls'][call_index],'T1_noise_removed')
            else:
                require(value['kind']=='T4','private_type_invalid')
                action = empty_action(action,catalog,controller)
            trajectory = checked_variant(changed,catalog,lambda x:runtime.ToolEnv('train',x,root=stage),controller,call_index,action,choices[call_index],recover=value['kind']=='T1')
            rebuilt = serialize(trajectory,catalog,controller)
            rebuilt.update(id=f"g1f:{value['kind']}:{noise['id']}",kind=value['kind'],noise_provenance=noise)
            rebuilt = with_date_table(rebuilt,controller)
            rebuilt.update(source_provenance=provenance,source_gold_hash=source_map[sid][0]['state_hash_final'],source_origin='C-invented-private',g1_pool='PRIVATE')
            require(value==rebuilt,'full_private_row_not_reproducible')
            # Replay the submitted current targets again with an independently opened env.
            env = runtime.ToolEnv('train',sid,root=stage)
            observed = {}
            calls = []
            for message in value['messages'][value['first_current_message']:]:
                for call in message.get('tool_calls',[]):
                    action = call['function']
                    require(env.validate(action['name'],action['arguments'])['ok'],'submitted_schema_rejected')
                    result = copy.deepcopy(env.call(action['name'],action['arguments']))
                    calls.append(action)
                    if action['name']!='sys.ask_missing_info':
                        observed[call['id']] = action['name'],result
                if message['role']=='tool':
                    name,result = observed.pop(message['tool_call_id'])
                    require(message['name']==name and json.loads(message['content'])==result,'submitted_observation_mismatch')
            require(not observed and env.get_tool_calls()==calls,'submitted_call_log_mismatch')
            require(env.get_state()==gold_state,'submitted_full_state_dictionary_mismatch')
            require(env.get_state_hash()==value['source_gold_hash'],'submitted_full_state_hash_mismatch')
            receipt = value['state_receipt']
            require(content_hash(env.get_state())==receipt['actual_final_sha256']==receipt['expected_final_sha256'],'state_receipt_mismatch')
            require(content_hash(calls)==receipt['actual_calls_sha256'],'calls_receipt_mismatch')
            receipts.append({'line':line,'pool_row_index':index,'kind':value['kind'],'batch':provenance['batch'],'source_line':provenance['source_line'],'error_line':noise['error_line'],'final_state_sha256':env.get_state_hash(),'calls_sha256':content_hash(calls),'full_source_reconstructed':True})
        except (ValueError,AssertionError,KeyError,TypeError,IndexError) as error:
            failures.append({'line':line,'pool_row_index':index,'reason':str(error)[:150],'type':type(error).__name__})
        if (len(receipts)+len(failures))%50==0:
            print(json.dumps({'checked_private':len(receipts),'failed':len(failures),'seconds':round(time.monotonic()-start,1)}),flush=True)
execution = {'status':'PASS' if not failures else 'FAIL','time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'request_time':request['time'],'arm_report_sha256':request['report_sha256'],'private_checked':len(receipts),'unique_private_sources':len(cache),'nonprivate_exact_previous_coverage':covered,'rows':2600,'by_type':dict(counts),'receipts':receipts,'failures':failures,'no_model_loaded':True,'no_training_rows_generated_or_saved':True,'final_g1_go':False}
save_new(H/'C/v26-g1f-v1-source-execution.json',execution)
print(json.dumps({k:v for k,v in execution.items() if k not in ['receipts','failures']}),flush=True)
require(not failures,'source_execution_failure')
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
tokenizer = AutoTokenizer.from_pretrained(BASE/'outputs/handoff/v20/qwen3-tokenizer',local_files_only=True)
require(hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()==arm_report['template_sha256'],'tokenizer_template_changed')
total = 0
with (folder/'training.jsonl').open() as targets:
    for number,(value,line) in enumerate(zip(selected,targets,strict=True),1):
        target = json.loads(line)
        require(target['id']==value['id'] and target['g1_pool']==value['g1_pool'],'packed_token_identity_mismatch')
        rendered = render_trajectory(value['messages'],value['tools'],tokenizer)
        for key in ['input_ids','labels','spans']:
            require(target[key]==rendered[key],'tokens_or_masks_mismatch')
        total += len(target['input_ids'])
        if number%400==0:
            print(json.dumps({'tokens_checked_rows':number,'seconds':round(time.monotonic()-start,1)}),flush=True)
require(total==pin['token_count'],'token_total_mismatch')
token_report={'status':'PASS','time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'request_time':request['time'],'arm_report_sha256':request['report_sha256'],'rows':2600,'token_count':total,'input_ids_labels_spans_match':True,'messages_sha256':sha(folder/'messages.jsonl'),'training_sha256':sha(folder/'training.jsonl'),'template_sha256':arm_report['template_sha256'],'no_network':True,'no_model_loaded':True,'final_g1_go':False}
save_new(H/'C/v26-g1f-v1-token-bindings.json',token_report)
print(json.dumps(token_report),flush=True)
