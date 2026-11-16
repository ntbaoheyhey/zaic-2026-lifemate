"""Verify original F4 replay input provenance without saving training material."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
SNAP = BASE / 'work/c-analysis/v26A-d32958db'
sys.path[:0] = [str(SNAP/'scripts'), str(SNAP/'src')]
from v26_g1_provenance import transform_gold
from v2010_prepare import unmask
from v20_prepare_g0 import whole_messages
from v22_data import noisy_view
from lifemate.native_agent import build_messages
from lifemate.data import make_input, tools_from_catalog
from build_trajectories import allowed_specs

H = BASE/'outputs/handoff/v22'
KIT = Path('/Users/bao/Downloads/train+public_test')
def load(p):
    return json.loads(p.read_text())
def rows(p):
    return [json.loads(line) for line in p.open() if line.strip()]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
request = load(H/'A2C.json')['g1_data_ready']
selected = set()
for arm in request['arms']:
    for row in rows(BASE/request['path']/arm/'messages.jsonl'):
        if row['g1_pool'] == 'F4_REPLAY':
            selected.add((row['dataset'],row['original_row_id']))
raw = {r['id']:r for r in rows(KIT/'train/train.jsonl')}
tasks = {r['id']:r for r in load(H.parent/'v20/g2-manifest-01/tasks.json')}
b6 = {r['id']:r for r in load(H.parent/'v19/b6-history20-v193-01/augmentation-outcomes.json')}
manifest = load(H/'datasets-zipformer-01/datasets.json')
replay = load(H/'A/g1/replay-v1/replay-report.json')
assert manifest['pools']['NOISY_ALL']['messages_sha256'] == replay['pools']['NOISY_ALL']['messages_sha256']
assert manifest['pools']['NOISY_ALL']['training_sha256'] == replay['pools']['NOISY_ALL']['training_sha256']
transcripts = {}
for path,digest in manifest['asr']['files'].items():
    assert sha(BASE/path) == digest
    for row in rows(BASE/path):
        clip = row.get('clip',row.get('audio'))
        assert clip not in transcripts or transcripts[clip] == row['text']
        transcripts[clip] = row['text']
train_clips = {r['audio'] for r in raw.values()}
train_clips.update(t['audio'] for r in raw.values() for t in r.get('history',[]) if t['role']=='user')
assert set(transcripts) <= train_clips
catalog = tools_from_catalog(KIT,'train')
counts,failures,checked = Counter(),[],[]
for line,original in enumerate(rows(H/'A/g1/replay-v1/F4-replay-messages.jsonl'),1):
    if (original['dataset'],original['id']) not in selected:
        continue
    row = unmask(original)
    sid = row['parent_id']
    try:
        if row['kind'] == 'program':
            task = tasks[sid]
            cat = {t['name']:t for app in load(BASE/task['catalog_path'])['apps'] for t in app['tools']}
            steps = [{'action':a,'result':v} for a,v in zip(task['reference_calls'],task['reference_results'],strict=True)]
            expected,tools,first = whole_messages({'id':row['id'],'item':task['visible_input'],'steps':steps},cat)
            assert expected == row['messages'],'invented_full_messages'
        else:
            changed,_ = transform_gold(raw[sid],{},row,b6)
            item = make_input(changed,'train')
            expected = build_messages(item,partial_capability_prompt=True)
            first = len(expected)
            tools = [{'type':'function','function':s} for s in allowed_specs(item,catalog)]
            if row['kind'] == 'noisy':
                assert row['asr_source'] == manifest['asr']['name']
                expected = noisy_view({'id':sid,'messages':expected},raw[sid],transcripts,row['asr_source'])['messages']
            assert expected == row['messages'][:row['first_current_message']],'train_full_input_messages'
        assert first == row['first_current_message'],'message_boundary'
        sort = lambda value:sorted(value,key=lambda tool:tool['function']['name'])
        assert sort(tools) == sort(row['tools']),'tools_schema'
        counts[row['kind']] += 1
        checked.append(line)
    except (AssertionError,ValueError,KeyError,TypeError) as error:
        failures.append({'replay_line':line,'kind':row['kind'],'reason':str(error)[:100]})
report = {
    'status':'PASS' if not failures else 'FAIL',
    'request_time':request['time'],'arm_report_sha256':request['report_sha256'],
    'scope':'Full input-prefix and schema reconstruction for every selected original F4 replay row; all invented messages reconstructed from pinned task visible input and reference results.',
    'checked':len(checked),'selected':len(selected),'by_kind':dict(counts),'failures':failures,
    'original_noisy_source':manifest['asr'],
    'original_noisy_train_clips_verified':len(transcripts),
    'replay_messages_sha256':sha(H/'A/g1/replay-v1/F4-replay-messages.jsonl'),
    'manifest_sha256':sha(H/'datasets-zipformer-01/datasets.json'),
    'previous_auditor_expectation_failure':{
        'path':'outputs/handoff/v22/C/v26-g1-replay-input-bindings.json',
        'sha256':sha(H/'C/v26-g1-replay-input-bindings.json'),
        'reason':'Initial auditor incorrectly assumed inherited F4 noisy replay used W-PM. Pinned original manifest and every row specify Zipformer; original Zipformer train-only transcript pins are used here. No data changed.'},
    'no_model_loaded':True,'no_training_rows_saved':True,
}
assert len(checked)+len(failures)==len(selected)
with (H/'C/v26-g1-replay-input-bindings-r2.json').open('x') as f:
    json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['failures','previous_auditor_expectation_failure']}))
print('failures',len(failures))
raise SystemExit(bool(failures))
