"""No model inference: freeze original-train next-call diagnostic prompts."""
import hashlib
import json
from pathlib import Path
from transformers import AutoTokenizer
from autopilot_state import atomic_write, now
from lifemate.data import tools_from_catalog
from lifemate.native_agent import parse_native_plan

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

base = Path('outputs/v11-p')
planpath = Path('research/lifemate/v11-p-research55-plan.json')
plan = json.loads(planpath.read_text())
out = base / 'research55-cpu-preflight-01.json'
assert not out.exists()
assert sha(plan['input']) == plan['input_sha256']
assert sha(base / 'research51-bill-binding-exposure-01.details.json') == plan['binding_details_sha256']
pilotpath = Path('outputs/kaggle/v11-r5-cuda-pilot-01/cuda-pilot.json')
pilot = json.loads(pilotpath.read_text())
allowed, excluded = set(pilot['allowed_sources']), set(pilot['excluded_sources'])
rows = {r['id']: r for r in map(json.loads, Path(plan['input']).read_text().splitlines())}
tokenizer = AutoTokenizer.from_pretrained('models/v10-d-main-4bit', local_files_only=True)
catalog = tools_from_catalog(Path('../../../Downloads/train+public_test'), 'train')
insertion = '\n' + plan['candidate_instruction'] + '\n'
prompts, cases = [], []
for identifier in plan['selected_ids']:
    row = rows[identifier]
    assert row['source_id'] in allowed
    assert not ({row['source_id']} | set(row['demonstration_sources'])) & excluded
    assert row['input_mode'] == 'gold' and not row['terminal']
    original = row['prompt']
    assert original.startswith('<|im_start|>system\n')
    boundary = original.index('<|im_end|>')
    assert 'CURRENT CONTEXT:' in original[:boundary]
    candidate = original[:boundary] + insertion + original[boundary:]
    assert candidate[:boundary] + candidate[boundary + len(insertion):] == original
    assert candidate.count(insertion) == 1
    assert original.endswith('<|im_start|>assistant\n<think>\n\n</think>\n\n')
    control_ids = tokenizer.encode(original, add_special_tokens=False)
    candidate_ids = tokenizer.encode(candidate, add_special_tokens=False)
    assert len(control_ids) == row['prompt_tokens']
    assert len(candidate_ids) + 256 <= 16384
    target = row['completion'].strip().removesuffix('<|im_end|>').rstrip()
    calls, _ = parse_native_plan(target, catalog)
    assert len(calls) == 1 and calls[0]['name'] == 'banking.transfer'
    prompts.append({'id': identifier, 'source_id': row['source_id'], 'control': original,
                    'candidate': candidate, 'target_calls': calls})
    cases.append({'id': identifier, 'source_id': row['source_id'], 'control_tokens': len(control_ids),
                  'candidate_tokens': len(candidate_ids), 'added_tokens': len(candidate_ids) - len(control_ids),
                  'control_sha256': hashlib.sha256(original.encode()).hexdigest(),
                  'candidate_sha256': hashlib.sha256(candidate.encode()).hexdigest()})
assert len(cases) == 7 and len({r['source_id'] for r in cases}) == 5
promptfile = base / 'research55-paired-prompts-01.json'
assert not promptfile.exists()
atomic_write(promptfile, prompts)
report = {'time': now(), 'status': 'PASS', 'plan': str(planpath), 'plan_sha256': sha(planpath),
          'script_sha256': sha(__file__), 'prompt_file': str(promptfile), 'prompt_file_sha256': sha(promptfile),
          'pilot_exclusion_sha256': sha(pilotpath), 'pairs': 7, 'independent_sources': 5,
          'all_nonintervention_bytes_identical': True, 'all_token_counts_match_frozen_control': True,
          'max_added_tokens': max(r['added_tokens'] for r in cases), 'cases': cases,
          'model_loaded': False, 'ToolEnv_created': False, 'production_runtime_changed': False,
          'limitation': 'Frozen E5 next-call feasibility only; not current MMR, full trajectory or score gain.'}
atomic_write(out, report)
print(json.dumps({k: report[k] for k in ['status', 'pairs', 'independent_sources', 'max_added_tokens', 'model_loaded']}))
