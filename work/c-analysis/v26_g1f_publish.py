"""Publish the separate, hash-bound G1f final data verdict."""
import ast
import copy
import fcntl
import hashlib
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parents[2]
MAIN=Path('/Users/bao/Documents/ChatGPT/zaic')
H=BASE/'outputs/handoff/v22'
def load(p):
    return json.loads(p.read_text())
def sha(p):
    result=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            result.update(chunk)
    return result.hexdigest()
def ev(name):
    p=H/'C'/name
    return {'path':str(p.relative_to(BASE)),'sha256':sha(p)}
def atomic(p,value):
    fd,tmp=tempfile.mkstemp(prefix=p.name+'.',dir=p.parent)
    with os.fdopen(fd,'w') as f:
        json.dump(value,f,ensure_ascii=False,indent=2);f.write(chr(10));f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
request=load(H/'A2C.json')['g1f_data_ready']
assert request['time']=='2026-11-15T02:51:24.418883+07:00'
assert request['report_sha256']=='9a4e39cccbef0f4824a9cf6665937f8d68e156240b388e24c1327f033a711056'
assert sha(BASE/request['report'])==request['report_sha256']
arm_report=load(BASE/request['report'])
pin=request['counts_and_pins']['G1f']
assert arm_report['arms']['G1f']==pin
folder=BASE/request['path']/'G1f'
assert sha(folder/'messages.jsonl')==pin['messages_sha256']
assert sha(folder/'training.jsonl')==pin['training_sha256']
assert sha(BASE/request['private_pool_report'])==request['private_pool_report_sha256']
assert sha(H/'C/v26-g1f-existing-private-sources.json')==request['private_source_index_sha256']
execution=load(H/'C/v26-g1f-v1-source-execution.json')
tokens=load(H/'C/v26-g1f-v1-token-bindings.json')
for component in [execution,tokens]:
    assert component['status']=='PASS'
    assert component['request_time']==request['time']
    assert component['arm_report_sha256']==request['report_sha256']
assert execution['private_checked']==390 and not execution['failures']
assert execution['nonprivate_exact_previous_coverage']==2210
assert execution['rows']==tokens['rows']==2600
assert tokens['training_sha256']==pin['training_sha256']
assert tokens['messages_sha256']==pin['messages_sha256']
assert tokens['token_count']==pin['token_count']
for name,digest in load(H/'C/v26-g1-token-bindings.json')['tokenizer_files_sha256'].items():
    assert sha(BASE/'outputs/handoff/v20/qwen3-tokenizer'/name)==digest
scan=load(H/'C/analysis-public/v26-g1f-v1-fivegrams.json')
scanned=scan['files'][0]
assert scanned['sha256']==pin['messages_sha256'] and scanned['rows']==2600
validation=load(H/'C/v26-g1f-v1-code-validation.json')
assert validation['status']=='PASS' and validation['A_code_commit']==request['A_code_commit']
for name,digest in validation['source_sha256'].items():
    assert sha(BASE/'work/c-analysis/v26A-1df37beb'/name)==digest
prior=load(H/'C/v26-g1-arms-v1-amended-final-review.json')
assert prior['status']=='GO'
assert sha(H/'C/v26-g1-arms-v1-amended-final-review.json')=='bd9567205ca006a5fc52ea742b03fb7859481119a9c3fac6ef8eb58d71e46514'
now=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
due=datetime.fromisoformat(request['deadline'])
report={
    'time':now.isoformat(),'status':'GO','reviewer':'C','stage':'C1',
    'scope':'Separate final C data-provenance GO for exact G1f arms-g1f-v1 only. The G1a-G1e verdict is preserved unchanged.',
    'policy':'research/lifemate/codex-v26-C.md C1 with independently verified user provenance amendment',
    'policy_sha256':sha(BASE/'research/lifemate/codex-v26-C.md'),
    'amendment':ev('v26-g1-user-amendment-verified.json'),
    'request_time':request['time'],'deadline':due.isoformat(),'within_deadline':now<=due,
    'deadline_delay_seconds':max(0,(now-due).total_seconds()),
    'request_report':request['report'],'request_report_sha256':request['report_sha256'],'arms_report_sha256':request['report_sha256'],
    'A_code_commit':request['A_code_commit'],'C_auditor_commit':'656e1763b65720ffc1f6b169788a2d70798406c9',
    'private_pool_report_sha256':request['private_pool_report_sha256'],'private_source_index_sha256':request['private_source_index_sha256'],
    'final_g1_go':True,'training_data_gate_passed':True,'launch_performed':False,'blockers':[],
    'arms':{'G1f':{'status':'GO','rows':2600,'by_type':pin['by_type'],'messages':str((folder/'messages.jsonl').relative_to(BASE)),'messages_sha256':pin['messages_sha256'],'training':str((folder/'training.jsonl').relative_to(BASE)),'training_sha256':pin['training_sha256'],'selected_ids_sha256':pin['selected_ids_sha256'],'raw_row_fivegram_matches':scanned['raw_row_fivegram_matches'],'rows_with_overlap':len(scanned['offending_rows']),'unresolved_provenance_rows':0}},
    'gates':{
        'source_provenance':{'status':'PASS','private_rows':390,'private_unique_sources':execution['unique_private_sources'],'original_private_batches':['c50','c51','c52'],'nonprivate_exact_previously_audited_rows':2210,'unexplained_row_content':0},
        'error_provenance':{'status':'PASS','selected_private_donor_entries_reproduced':390,'train_error_table_sha256':request['train_error_table_sha256'],'report':ev('v26-g1-error-provenance-r2.json')},
        'private_receipts':{'status':'PASS_PINNED_RETAINED_RECEIPTS','index':ev('v26-g1f-existing-private-sources.json'),'selected_fixtures_match_accepted_source_lines':True,'hold_parents_excluded':True,'quality_exclusion_snapshot_checked':True,'limitation':'Original private-upload and saved-readback evidence retained and rehashed in the source index; no new remote privacy or network check was performed.'},
        'execution':{'status':'PASS','fresh_private_rows':390,'history_executed_before_current_turn':True,'gold_source_calls_and_observations_verified':True,'submitted_calls_and_observations_verified':True,'full_final_state_dictionaries_equal_source_gold':True,'all_attached_state_and_call_hashes_match':True,'nonprivate_exact_previous_execution_coverage':2210},
        'fivegrams':{'status':'RESOLVED_BY_VERIFIED_PROVENANCE_UNDER_USER_AMENDMENT','raw_row_fivegram_matches':scanned['raw_row_fivegram_matches'],'rows_with_overlap':len(scanned['offending_rows']),'unresolved_rows':0,'generic_exceptions':[],'reason':'Exact complete row reconstruction establishes the permitted source for all selected private content; remaining rows are exact members of the previously audited train/original replay pools. Overlap counts remain audit signals and are not represented as zero.'},
        'tokenization':{'status':'PASS','rows':2600,'tokens':tokens['token_count'],'input_ids_labels_and_spans_match':True,'context_max':pin['max_tokens']}
    },
    'corpus':scan['corpus'],
    'evidence':[ev(name) for name in ['v26-g1f-v1-source-execution.json','v26-g1f-v1-token-bindings.json','v26-g1f-v1-code-validation.json','analysis-public/v26-g1f-v1-fivegrams.json','v26-g1f-existing-private-sources.json','v26-g1-arms-v1-amended-final-review.json']],
    'auditor_source':{'path':'work/c-analysis/v26_g1f_review.py','sha256':sha(BASE/'work/c-analysis/v26_g1f_review.py')},
    'runtime_scope':'Unmodified organizer public-split executable code and tool schemas; only pinned invented C environments and train ASR error donors supply private training content. Public sample environments/transcripts are read only by the quarantined overlap audit.',
    'public_content_handling':'Only counts, hashes, row locations and generic findings are published. Matched public wording remains in C analysis-public quarantine.',
    'remaining_launch_gates':'A retains responsibility for live quota/claims, lane deadline, budgets and unchanged pilot/stop gates. No training, public delivery or Docker action is performed by C.',
}
consumer=MAIN/'.worktrees/train/scripts/v26a_training_plan.py'
tree=ast.parse(consumer.read_text())
function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='approved_review')
namespace={'datetime':datetime,'hashlib':hashlib,'json':json}
exec(compile(ast.Module(body=[function],type_ignores=[]),str(consumer),'exec'),namespace)
result=namespace['approved_review'](request,{'g1_leak_verdict':report},arm_report,'G1f',request['report_sha256'])
assert result['training_sha256']==pin['training_sha256']
report['consumer_binding_check']={'status':'PASS','arm':'G1f','source_sha256':sha(consumer),'scope':'Pure approval function; no job preparation or launch'}
destination=H/'C/v26-g1f-v1-final-review.json'
with (H/'A2C.json.lock').open('a+') as request_lock:
    fcntl.flock(request_lock,fcntl.LOCK_EX)
    assert load(H/'A2C.json')['g1f_data_ready']==request
    with (H/'C2A.json.lock').open('a+') as response_lock:
        fcntl.flock(response_lock,fcntl.LOCK_EX)
        bus=load(H/'C2A.json')
        original_five=copy.deepcopy(bus['g1_leak_verdict'])
        assert original_five['report_sha256']=='bd9567205ca006a5fc52ea742b03fb7859481119a9c3fac6ef8eb58d71e46514'
        with destination.open('x') as handle:
            json.dump(report,handle,ensure_ascii=False,indent=2);handle.write(chr(10));handle.flush();os.fsync(handle.fileno())
        published={**report,'report':str(destination.relative_to(BASE)),'report_sha256':sha(destination)}
        if bus.get('g1f_leak_verdict'):
            bus.setdefault('g1f_leak_verdict_history',[]).append(bus['g1f_leak_verdict'])
        bus['g1f_leak_verdict']=published
        bus['g1f_rereview']={'status':'COMPLETE_GO','time':report['time'],'request_time':request['time'],'due':request['deadline'],'report':published['report'],'report_sha256':published['report_sha256'],'final_g1_go':True}
        bus['updated_at']=report['time']
        atomic(H/'C2A.json',bus)
        reread=load(H/'C2A.json')
        assert reread['g1_leak_verdict']==original_five and reread['g1f_leak_verdict']==published
marker={'time':report['time'],'stage':'C1','status':'DONE_FOR_CURRENT_SIX_PINNED_ARMS','G1a_G1e':ev('v26-g1-arms-v1-amended-final-review.json'),'G1f':ev('v26-g1f-v1-final-review.json'),'scope':'All current G1 requests answered with exact-input final GO. Future changed rows require a fresh review.'}
with (H/'v26C-C1.done').open('x') as handle:
    json.dump(marker,handle,indent=2);handle.write(chr(10))
print(json.dumps({'status':'GO','arm':'G1f','time':report['time'],'within_deadline':report['within_deadline'],'report_sha256':published['report_sha256'],'C1_done':True,'G1a_G1e_unchanged':True}))
