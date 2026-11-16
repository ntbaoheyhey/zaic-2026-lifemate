"""Publish an immutable exact-input verdict after completed independent audits."""
import ast
import copy
import fcntl
import hashlib
import json
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parents[2]
H = BASE/'outputs/handoff/v22'
MAIN = Path('/Users/bao/Documents/ChatGPT/zaic')
KIT = Path('/Users/bao/Downloads/train+public_test')
REQUEST_TIME = '2026-11-15T02:30:41.557087+07:00'
ARM_PIN = '3c05cb98fa8cbbec773320fd2c890af16116ff10b986daf1013c4e02fed0dc6e'
NAMES = ['G1a','G1b','G1c','G1d','G1e']
def load(p):
    return json.loads(p.read_text())
def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()
def rows(p):
    return [json.loads(line) for line in p.open() if line.strip()]
def evidence(name):
    p = H/'C'/name
    return {'path':str(p.relative_to(BASE)),'sha256':sha(p)}
def atomic(p,obj):
    fd,tmp = tempfile.mkstemp(prefix=p.name+'.',dir=p.parent)
    with os.fdopen(fd,'w') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
request = load(H/'A2C.json')['g1_data_ready']
assert request['time'] == REQUEST_TIME
assert request['report_sha256'] == ARM_PIN == sha(BASE/request['report'])
assert request['arms'] == NAMES
arm_report = load(BASE/request['report'])
assert arm_report['arms'] == request['counts_and_pins']
assert sha(H/'A/g1/data-v1/data-report.json') == request['pools_report_sha256']
for name,digest in request['code_sha256'].items():
    assert sha(BASE/'work/c-analysis/v26A-d32958db'/name) == digest
selected = set()
arms = {}
old = load(H/'C/v26-g1-arms-v1-final-review.json')
assert sha(H/'C/v26-g1-arms-v1-final-review.json') == '024846cf0a43a8d325528d0142376d71b55044914e0aa4fbb7dbd6cead283e14'
for name in NAMES:
    pin = request['counts_and_pins'][name]
    folder = BASE/request['path']/name
    assert sha(folder/'messages.jsonl') == pin['messages_sha256']
    assert sha(folder/'training.jsonl') == pin['training_sha256']
    values = rows(folder/'messages.jsonl')
    assert len(values) == pin['rows'] == 2600
    selected.update((r['g1_pool'],r['pool_row_index']) for r in values)
    arms[name] = {
        'status':'GO','rows':2600,'by_type':pin['by_type'],
        'messages':str((folder/'messages.jsonl').relative_to(BASE)),
        'messages_sha256':pin['messages_sha256'],
        'training':str((folder/'training.jsonl').relative_to(BASE)),
        'training_sha256':pin['training_sha256'],
        'selected_ids_sha256':pin['selected_ids_sha256'],
        'raw_row_fivegram_matches':old['arms'][name]['raw_row_fivegram_matches'],
        'rows_with_overlap':old['arms'][name]['rows_with_overlap'],
        'overlap_resolution':'Exact source reconstruction and independent ToolEnv execution under the verified user amendment.',
        'unresolved_provenance_rows':0,
    }
program = load(H/'C/v26-g1-rereview-program-r1.json')
train = load(H/'C/v26-g1-rereview-train-r2.json')
tokens = load(H/'C/v26-g1-token-bindings.json')
prefix = load(H/'C/v26-g1-replay-input-bindings-r2.json')
for component in [program,train,tokens,prefix]:
    assert component['status']=='PASS'
    assert component['request_time']==REQUEST_TIME
    assert component['arm_report_sha256']==ARM_PIN
    assert not component.get('failures',[])
pset = {(r['pool'],r['pool_row_index']) for r in program['receipts']}
tset = {(r['pool'],r['pool_row_index']) for r in train['receipts']}
assert not pset&tset
assert pset|tset == selected
assert len(selected)==tokens['unique_pool_rows_rendered']==3214
assert len(pset)==program['checked']==198
assert len(tset)==train['checked']==3016
assert prefix['checked']==prefix['selected']==1820
assert all(r['source_reproduced'] for r in program['receipts']+train['receipts'])
assert all(tokens['arms'][name]==2600 for name in NAMES)
assert tokens['template_sha256']==arm_report['template_sha256']
err = load(H/'C/v26-g1-error-provenance-r2.json')
assert err['status']=='PASS' and not err['offending_rows']
assert sha(KIT/'train/train.jsonl')==err['inputs_sha256']['train/train.jsonl']
for name,digest in err['outputs_sha256'].items():
    assert sha(H/'A/g1'/name)==digest
for name,digest in err['inputs_sha256'].items():
    if name!='train/train.jsonl':
        assert sha(H/name)==digest
amendment = load(H/'C/v26-g1-user-amendment-verified.json')
assert amendment['time']==REQUEST_TIME
assert sha(BASE/amendment['concrete_reviewed_proposal'])==amendment['proposal_sha256']
assert amendment['approved_scope']==load(H/'A2C.json')['g1_gate_user_amendment']['approved_scope']
now = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))
deadline = datetime.fromisoformat(REQUEST_TIME)+timedelta(minutes=30)
report = {
    'time':now.isoformat(),'status':'GO','reviewer':'C','stage':'C1',
    'policy':'research/lifemate/codex-v26-C.md C1 with explicit user amendment verified in lane A',
    'policy_sha256':sha(BASE/'research/lifemate/codex-v26-C.md'),
    'amendment':evidence('v26-g1-user-amendment-verified.json'),
    'request_time':REQUEST_TIME,'deadline':deadline.isoformat(),
    'within_deadline':now<=deadline,'deadline_delay_seconds':max(0,(now-deadline).total_seconds()),
    'scope':'Final C data-provenance GO for exact unchanged G1a-G1e arms-v1 only; G1f is excluded.',
    'request_report':request['report'],'request_report_sha256':ARM_PIN,'arms_report_sha256':ARM_PIN,
    'pools_report_sha256':request['pools_report_sha256'],
    'A_code_commit':request['code_commit'],'C_auditor_commit':'656e1763b65720ffc1f6b169788a2d70798406c9',
    'final_g1_go':True,'training_data_gate_passed':True,'launch_performed':False,
    'arms':arms,'blockers':[],
    'gates':{
        'source_provenance':{'status':'PASS_UNDER_USER_AMENDMENT','unique_pool_rows':3214,'train_derived':3016,'original_invented_replay':198,'selected_arm_row_occurrences':13000,'replay_input_and_schema_reconstruction':1820,'unexplained_row_content':0},
        'error_provenance':{'status':'PASS','error_rows':13868,'train_sources':1545,'train_clips':5036,'crossfit_sources':['W-PM','ASR2'],'report':evidence('v26-g1-error-provenance-r2.json')},
        'fivegrams':{'status':'RESOLVED_BY_VERIFIED_PROVENANCE_UNDER_USER_AMENDMENT','raw_overlap_preserved':True,'unresolved_rows':0,'generic_exceptions':[],'reason':'Every selected row is reconstructed from its verified train or original invented source and the pinned generic D format. Nonzero overlap remains an audit signal and is not represented as zero or as contamination.'},
        'execution':{'status':'PASS','fresh_real_ToolEnv_rows':3214,'masked_replay_rows_independently_unmasked':110,'source_call_logs_and_observations_match':True,'full_final_state_matches_source_gold':True},
        'tokenization':{'status':'PASS','unique_rows':3214,'arm_row_occurrences':13000,'input_ids_labels_and_spans_match':True,'G1c_G1d_bytes_equal_G1a':True},
        'G1f_private_receipts':'NOT_APPLICABLE_TO_THIS_REQUEST; final G1f review still required',
    },
    'corpus':old['corpus'],
    'evidence':[evidence(n) for n in ['v26-g1-rereview-program-r1.json','v26-g1-rereview-train-r2.json','v26-g1-token-bindings.json','v26-g1-replay-input-bindings-r2.json','v26-g1-audit-validation.json','analysis-public/v26-arms-v1-fivegrams.json','analysis-public/v26-arms-v1-structure.json']],
    'auditor_sources':[{'path':str(p.relative_to(BASE)),'sha256':sha(p)} for p in [BASE/'work/c-analysis/v26_g1_rereview.py',BASE/'work/c-analysis/v26_g1_replay_inputs.py']],
    'original_noisy_replay':'The inherited F4 NOISY_ALL rows retain pinned Zipformer train transcripts; they are not represented as the new W-PM/ASR2 cross-fit error-derived rows.',
    'auditor_corrections':['train-r1 retained root _meta in the expected dictionary; the kit omits it. train-r2 removes only that metadata before exact state comparison.','replay-input-bindings r1 incorrectly expected W-PM for inherited F4 noisy rows. r2 uses independently rehashed original Zipformer transcript pins and verifies all 5036 keys are train clips. No training data changed.'],
    'prior_verdict':evidence('v26-g1-arms-v1-final-review.json'),
    'prior_verdict_disposition':'Preserved immutable historical NO-GO under the former literal C1(1)/(3) gates; superseded for these exact five arms only by this completed amended review.',
    'public_content_handling':'Matched public wording stays in C analysis-public quarantine. Only counts, hashes, row locations and generic findings are published.',
    'remaining_launch_gates':'A retains responsibility for its live quota/claim checks, lane deadline, per-job budgets and unchanged pilot/stop gates. This report does not launch jobs or approve G1f, public delivery, or Docker.',
    'C1_completion_marker':'Pending final G1f request/review; no whole-step DONE claimed.',
}
# Exercise the actual pure A consumer on this concrete verdict, without preparing a job.
consumer_path = MAIN/'.worktrees/train/scripts/v26a_training_plan.py'
tree = ast.parse(consumer_path.read_text())
func = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='approved_review')
namespace = {'datetime':datetime,'hashlib':hashlib,'json':json}
exec(compile(ast.Module(body=[func],type_ignores=[]),str(consumer_path),'exec'),namespace)
response = {'g1_leak_verdict':report}
for arm in NAMES:
    result = namespace['approved_review'](request,response,arm_report,arm,ARM_PIN)
    assert result['training_sha256']==arms[arm]['training_sha256']
report['consumer_binding_check']={'status':'PASS','arms':NAMES,'source_sha256':sha(consumer_path),'scope':'Pure approved_review function only; no job preparation or launch'}
report_path = H/'C/v26-g1-arms-v1-amended-final-review.json'
with (H/'A2C.json.lock').open('a+') as request_lock:
    fcntl.flock(request_lock,fcntl.LOCK_EX)
    assert load(H/'A2C.json')['g1_data_ready']==request
    with (H/'C2A.json.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        bus = load(H/'C2A.json')
        prior = copy.deepcopy(bus.get('g1_leak_verdict'))
        with report_path.open('x') as f:
            json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        published = {**report,'report':str(report_path.relative_to(BASE)),'report_sha256':sha(report_path)}
        history = bus.setdefault('g1_leak_verdict_history',[])
        if prior and prior not in history:
            history.append(prior)
        bus['g1_leak_verdict'] = published
        bus['g1_rereview'] = {'status':'COMPLETE_GO','time':report['time'],'request_time':REQUEST_TIME,'due':deadline.isoformat(),'report':published['report'],'report_sha256':published['report_sha256'],'arms':NAMES,'G1f':'NOT_REVIEWED','final_g1_go':True}
        bus['updated_at'] = report['time']
        atomic(H/'C2A.json',bus)
        assert load(H/'C2A.json')['g1_leak_verdict']==published
print(json.dumps({'status':'GO','time':report['time'],'within_deadline':report['within_deadline'],'report':published['report'],'sha256':published['report_sha256'],'arms':NAMES,'consumer_binding_check':'PASS'}))
