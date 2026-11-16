from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import base64
import hashlib
import json
import sys
import zlib

C = Path.cwd()
R = Path('/Users/bao/Documents/ChatGPT/zaic')
sys.path.insert(0, str(C / 'scripts'))
from v26_counters import read_rows, summarize

def load(p):
    return json.loads(p.read_text())

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def bytes_sha(value):
    return hashlib.sha256(value).hexdigest()

base = R / 'outputs/handoff/v22'
input_path = base / 'A/g1/pilot-counters-v261.json'
intake = load(input_path)
reviews = [base / 'C/v26-g1-arms-v1-amended-final-review.json', base / 'C/v26-g1f-v1-final-review.json']
approved = {}
for p in reviews:
    d = load(p)
    assert d['status'] == 'GO'
    approved.update(d['arms'])
kit = Path.home() / 'Downloads/train+public_test'
samples = read_rows([kit / 'train/train.jsonl'])
catalog = load(kit / 'train/train_tools_catalog.json')
seen = {a['id'] for a in catalog['apps']}
rows = []
for item in intake['rows']:
    arm, job = item['arm'], item['job']
    root = R / 'outputs/kaggle' / job
    collected = root / 'collected'
    plan_path = root / 'launch/plan.local.json'
    plan = load(plan_path)
    receipt = load(collected / 'collection.json')
    provenance = load(collected / 'fit/input-provenance.json')
    latest = load(collected / 'fit/latest.json')
    cp = collected / 'fit/checkpoints' / latest['checkpoint']
    training = load(cp / 'training.json')
    resume = load(cp / 'resume-receipt.json')
    spec = load(collected / 'g1-spec.json')
    score_path = base / 'A/g1' / (job.removeprefix('v26a-').replace('-pilot-', '-pilot') + '-a152-score.json')
    score = load(score_path)
    expected = approved[arm]
    checks = {}
    checks['exact_approved_training_file'] = sha(R / expected['training']) == expected['training_sha256']
    checks['sealed_plan_and_score'] = sha(plan_path) == score['plan_sha256'] == item['pilot_gate']['plan_sha256'] == load(root / 'launch/cpu-preflight.json')['plan_sha256']
    checks['terminal_collection'] = receipt['job'] == job and receipt['remote_status'] == 'COMPLETE'
    checks['collection_pin'] = sha(collected / 'collection.json') == score['collection_sha256'] == item['collection_sha256']
    checks['all_collected_file_bytes'] = all((collected / n).is_relative_to(collected) and sha(collected / n) == pin for n, pin in receipt['files_sha256'].items())
    checks['score_receipt_pin'] = sha(score_path) == item['pilot_score_sha256']
    checks['training_pins'] = all(value == expected['training_sha256'] for value in [plan['config']['pool_pins']['G1_MIX'], plan['pins']['pools/G1_MIX.jsonl'], provenance['pool_pins']['G1_MIX'], score['training_sha256'], plan['g1_review']['training_sha256']])
    checks['runtime_provenance'] = provenance['file_pins'] == plan['pins'] and provenance['g1_review'] == plan['g1_review'] and provenance['arm'] == plan['config']['arm']
    checks['review_receipt_identity'] = plan['g1_review']['verdict'] == 'GO' and plan['g1_review']['arm'] == arm
    checks['uploaded_label_flags'] = all(plan[k] is False and provenance[k] is False for k in ['evaluation_labels_uploaded', 'final_states_uploaded'])
    asset = next(x for x in plan['external_assets'] if 'G1_MIX' in x['name'])
    asset_path = root / 'shared-assets' / asset['name']
    payload = load(plan_path)['files'] if not asset_path.exists() else json.loads(zlib.decompress(asset_path.read_bytes()))
    training_payload = base64.b64decode(payload['pools/G1_MIX.jsonl'], validate=True)
    checks['sealed_training_payload'] = sha(asset_path) == asset['sha256'] and bytes_sha(training_payload) == expected['training_sha256']
    del payload, training_payload
    checks['checkpoint_record_binding'] = sha(cp / 'training.json') == spec['checkpoint_record_sha256'] == resume['files_sha256']['training.json']
    checks['checkpoint_provenance_binding'] = sha(cp / 'input-provenance.json') == spec['training_provenance_sha256'] == resume['files_sha256']['input-provenance.json']
    checks['adapter_pin_binding'] = spec['adapter_sha256'] == training['adapter_sha256'] and all(resume['files_sha256']['adapter/' + name] == pin for name, pin in training['adapter_sha256'].items())
    checks['cursor_binding'] = all(item['sources_seen'] == x for x in [score['sources_seen'], latest['sources_seen'], training['state']['sources_seen'], resume['next_position']['sources_seen']]) and resume['fingerprint'] == training['state']['fingerprint']
    parent = R / 'outputs/kaggle' / item['parent_job']
    parent_receipt = load(parent / 'collected/collection.json')
    parent_plan = load(parent / 'launch/plan.local.json')
    parent_provenance = load(parent / 'collected/input-provenance.json')
    parent_spec = parent_provenance['spec']
    checks['matched_parent_collection'] = sha(parent / 'collected/collection.json') == item['parent_collection_sha256'] and parent_receipt['remote_status'] == 'COMPLETE'
    checks['matched_parent_plan'] = sha(parent / 'launch/plan.local.json') == score['parent_plan_sha256'] == item['pilot_gate']['parent_plan_sha256']
    stack_fields = ['controller','alpha','asr_sha256','base_sha256','evaluation_manifest_sha256']
    checks['matched_parent_stack'] = all(spec[k] == parent_spec[k] == score['stack'][k] for k in stack_fields)
    checks['date_only_flags'] = spec['controller']['date_table'] is True and spec['controller']['recover_empty_search'] is False and spec['controller']['untranslated_fallback'] is False
    pred = read_rows([collected / f'p{i}/A152.jsonl' for i in (0,1)])
    trace = read_rows([collected / f'p{i}/A152.traces.jsonl' for i in (0,1)])
    reference = read_rows([parent / f'collected/p{i}/A152.jsonl' for i in (0,1)])
    checks['parent_trace_bytes'] = all(sha(parent / 'collected' / name) == pin for name,pin in parent_receipt['files_sha256'].items() if name.startswith(('p0/','p1/')))
    counters, _ = summarize(pred,trace,samples,catalog,seen,reference,'unknown')
    counter_diff = {k: {'independent':v, 'A_reported':item['counters'].get(k)} for k,v in counters.items() if k != 'samples_over_27_5s_on_t4' and v != item['counters'].get(k)}
    checks['independent_counters'] = not counter_diff
    checks['complete_A152'] = len(pred) == len(trace) == len(reference) == 152
    checks['pilot_gate_arithmetic'] = score['value'] >= item['pilot_gate']['parent_value'] - 1 and counters['empty_predictions'] <= item['pilot_gate']['parent_empty'] + 2 and score['pilot_gate'] == item['pilot_gate']
    checks['evaluation_flags_match_measured'] = all(load(collected / f'p{i}/A152.run.json')['watchdog_seconds'] == 50 for i in (0,1))
    continuation_reviews = []
    for path in (R / 'outputs/kaggle').glob(f'v26a-{arm.lower()}-*/launch/plan.local.json'):
        if path == plan_path:
            continue
        cont = load(path)
        if cont.get('resume',{}).get('parent_job') != job:
            continue
        rs = cont['resume']
        cc = {'receipt': rs['receipt_sha256'] == sha(cp / 'resume-receipt.json'), 'next_position': rs['next_position'] == resume['next_position'], 'data_pin': cont['config']['pool_pins']['G1_MIX'] == expected['training_sha256'], 'initializer_unchanged': cont['init_spec'] == plan['init_spec'], 'resume_helper_source': cont['pins']['scripts/v22_resume.py'] == sha(R / '.worktrees/train/scripts/v22_resume.py')}
        continuation_reviews.append({'job': cont['job'], 'plan_sha256': sha(path), 'mode': cont['mode'], 'checks': cc, 'status': 'PASS' if all(cc.values()) else 'FAIL', 'scope': 'Prepared plan binding only. Original initializer remains unchanged; exact resumed adapter/optimizer/state are bound through resume.receipt_sha256 and the reviewed v22_resume helper. No launch or runtime success inferred.'})
    checks['available_continuation_bindings'] = all(x['status'] == 'PASS' for x in continuation_reviews)
    warnings = []
    if spec.get('skipped_steps') != training['state'].get('skips'):
        warnings.append({'field':'g1-spec.skipped_steps','reported':spec.get('skipped_steps'),'checkpoint_state_skips':training['state'].get('skips'),'reason':'Metadata differs from this checkpoint state; appears inherited from the initialization spec. Use exact checkpoint training state for skip counts.'})
    rows.append({'arm':arm,'job':job,'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,'training_sha256':expected['training_sha256'],'checkpoint_record_sha256':sha(cp / 'training.json'),'resume_receipt_sha256':sha(cp / 'resume-receipt.json'),'sources_seen':item['sources_seen'],'collected_file_count_rehashed':len(receipt['files_sha256']),'counter_differences':counter_diff,'counters':counters,'continuations':continuation_reviews,'metadata_advisories':warnings,'A152_score_recomputed':False,'adapter_and_optimizer_weights_downloaded_or_rehashed':False})
    print(arm,rows[-1]['status'],'checks',len(checks),'continuations',len(continuation_reviews),'advisories',len(warnings),flush=True)
report = {'time':datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),'status':'PASS_INPUT_CHECKPOINT_AND_COUNTER_BINDING' if all(x['status']=='PASS' for x in rows) else 'BINDING_DISCREPANCY','reviewer':'C','policy':'v26.1 R5 and R9 proactive checkpoint review','scope':'Independent local sealed training payload, collected evidence, checkpoint metadata, prepared continuation and label-free A152 counter checks. Existing data GO is preserved. No training, model inference, public score or final selection is claimed. Remote adapter/optimizer byte hashes are compared across receipts, not downloaded or independently rehashed. T4 hardware is not established by enable_gpu alone, so the independent timing field is hardware-neutral.','source_sha256':sha(Path(__file__)),'audit_revision_note':'The initial unshared draft incorrectly compared init_spec to the resumed checkpoint. Inspection established that init_spec retains the original base and resume.receipt_sha256 binds the later adapter and optimizer; the corrected checks follow that contract.', 'resume_helper_sha256':sha(R/'.worktrees/train/scripts/v22_resume.py'),'input':str(input_path.relative_to(R)),'input_sha256':sha(input_path),'counter_source_sha256':sha(C/'scripts/v26_counters.py'),'review_pins':{str(p.relative_to(R)):sha(p) for p in reviews},'train_input_sha256':sha(kit/'train/train.jsonl'),'catalog_sha256':sha(kit/'train/train_tools_catalog.json'),'rows':rows}
out=base/'C/v261-g1-checkpoint-binding-review.json'
out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(report['status'],str(out.relative_to(R)),sha(out))
