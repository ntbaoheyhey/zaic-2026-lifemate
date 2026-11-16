"""Check the pending audio gates' exact history contract, without model calls."""
import base64
import datetime
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from lifemate.asr import audio_references, transcribe_row
from lifemate.data import make_input
from lifemate.native_agent import build_messages

data_root = Path(sys.argv[1])
raw = {r['id']: r for r in map(json.loads, (data_root / 'train/train.jsonl').read_text().splitlines())}
paths = ['src/lifemate/asr.py', 'src/lifemate/data.py',
         'src/lifemate/native_agent.py', 'src/lifemate/pipeline.py',
         'scripts/submission_runtime.py', 'scripts/cuda_audio.py',
         'scripts/v20_g1_evaluate.py']
reports = []
for job in ['v20-i22-heldout-01', 'v20-s3-epoch01-eval-01']:
    plan = json.loads((ROOT / 'kaggle/jobs' / job / 'plan.local.json').read_text())
    source_pins = {}
    for name in paths:
        sealed = base64.b64decode(plan['files'][name])
        assert sealed == (ROOT / name).read_bytes(), name
        source_pins[name] = hashlib.sha256(sealed).hexdigest()
        assert source_pins[name] == plan['pins'][name], name
    audio = [json.loads(line) for line in base64.b64decode(plan['files']['g1-evaluation/audio.jsonl']).splitlines()]
    assert len(audio) == 152
    history_rows = history_users = history_tools = unused_history_gold_fields = 0
    for row in audio:
        original = raw[row['id']]
        golden = make_input(original, 'train')
        refs = audio_references(row)
        turns = [t for t in original['history'] if t['role'] == 'user'] + [original]
        gold_map = {t['audio']: t['audio_text'] for t in turns}
        assert set(gold_map) == set(refs)
        assert 'audio_text' not in row
        unused_history_gold_fields += sum('audio_text' in t for t in row['history'] if t['role'] == 'user')
        expected_paths = [str((data_root / 'train' / r).resolve()) for r in refs]

        class RecordedGoldASR:
            def __init__(self):
                self.paths = []

            def transcribe(self, path, deadline=None, **kwargs):
                self.paths.append(str(path))
                return gold_map[str(path.relative_to(data_root / 'train'))]

        fake = RecordedGoldASR()
        mapping, segments = transcribe_row(row, data_root, 'train', fake)
        assert fake.paths == expected_paths
        assert len(segments) == len(refs)
        decoded = make_input(row, 'train', mapping)
        assert decoded == golden
        assert build_messages(decoded) == build_messages(golden)
        sentinel = {ref: 'synthetic transcript ' + str(i) for i, ref in enumerate(refs)}
        perturbed = make_input(row, 'train', sentinel)
        assert perturbed['request'] == sentinel[row['audio']]
        for before, after in zip(row['history'], perturbed['history'], strict=True):
            if before['role'] == 'user':
                assert after['text'] == sentinel[before['audio']]
            else:
                assert after == {k: before[k] for k in ('role', 'text', 'tool_calls', 'tool_results') if k in before}
        history_rows += bool(row['history'])
        history_users += sum(t['role'] == 'user' for t in row['history'])
        history_tools += sum(len(t.get('tool_calls', [])) for t in row['history'])
    reports.append({'job': job, 'audio_rows': len(audio), 'rows_with_history': history_rows,
                    'historical_user_turns': history_users, 'historical_tool_calls': history_tools,
                    'historical_gold_fields_present_but_overridden': unused_history_gold_fields,
                    'gold_substitution_item_and_message_parity': True,
                    'independent_current_and_history_substitution': True,
                    'chronological_audio_reference_dispatch': True,
                    'exact_running_source_pins': source_pins})
report = {'time': datetime.datetime.now().astimezone().isoformat(),
          'decision': 'Keep the pending I22/S3 audio gates; no distinct history-rendering defect found.',
          'scope': 'Exact sealed sources and local train-only A152 inputs; deterministic gold-ASR substitution, not ASR quality.',
          'jobs': reports, 'new_model_inference': False, 'public_inputs_read': False,
          'training_or_controller_change': False, 'gpu_hours': 0,
          'limits': 'Does not establish actual ASR accuracy or attribute unmatched H150/A152 differences to ASR.',
          'next': 'Collect and score the running full panels under their existing gates.'}
output = ROOT / 'work/v2010-audio-contract/decision.json'
assert not output.exists()
output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'jobs'}))
print(json.dumps([{k: v for k, v in r.items() if k != 'exact_running_source_pins'} for r in reports]))
