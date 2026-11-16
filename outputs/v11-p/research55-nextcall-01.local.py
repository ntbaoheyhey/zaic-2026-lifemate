"""Frozen seven-prefix feasibility experiment; no environment actions or score claims."""
import hashlib
import json
import os
import time
from pathlib import Path
from autopilot_state import atomic_write, now
from lifemate.data import tools_from_catalog
from lifemate.native_agent import native_protocol, parse_native_plan

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

base = Path('outputs/v11-p')
out = base / 'research55-nextcall-01.json'
events = base / 'research55-nextcall-01.events.jsonl'
assert not out.exists() and not events.exists()
planpath = Path('research/lifemate/v11-p-research55-plan.json')
plan = json.loads(planpath.read_text())
preflight = json.loads((base / 'research55-cpu-preflight-01.json').read_text())
assert preflight['status'] == 'PASS' and sha(planpath) == preflight['plan_sha256']
assert sha(preflight['prompt_file']) == preflight['prompt_file_sha256']
cases = json.loads(Path(preflight['prompt_file']).read_text())
assert [r['id'] for r in cases] == plan['selected_ids']
owner = json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
assert owner['job'] == 'v11-p-binding-nextcall55' and owner['session'] == 'P'
assert owner['pid'] == os.getppid()

def active():
    state = json.loads(Path('outputs/autopilot-state.json').read_text())
    assert not state.get('user_paused') and not state.get('p2_v5', {}).get('user_paused')

active()
modelpath = Path('models/v10-d-main-4bit')
manifest = json.loads((modelpath / 'run.json').read_text())
for name, expected in manifest['output_sha256'].items():
    assert sha(modelpath / name) == expected, name
import mlx.core as mx
from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler
from mlx_lm.models.cache import make_prompt_cache

model, tokenizer = load(str(modelpath))
sampler = make_sampler(temp=0)
protocol = native_protocol(tokenizer.chat_template)
catalog = tools_from_catalog(Path('../../../Downloads/train+public_test'), 'train')
results = []
for index, case in enumerate(cases):
    # Balance order in advance; reset cache and seed independently for each arm.
    for arm in (['control', 'candidate'] if index % 2 == 0 else ['candidate', 'control']):
        active()
        mx.random.seed(2026)
        prompt = tokenizer.encode(case[arm], add_special_tokens=False)
        assert len(prompt) + 256 <= 16384
        cache = make_prompt_cache(model)
        started = time.monotonic()
        deadline = started + 60
        pieces, timed_out, parse_error = [], False, None
        def progress(processed, total):
            if time.monotonic() >= deadline:
                raise TimeoutError('Frozen next-call prefill deadline')
        stream = stream_generate(model, tokenizer, prompt=prompt, max_tokens=256,
            sampler=sampler, prompt_cache=cache, prefill_step_size=512,
            prompt_progress_callback=progress)
        try:
            for token in stream:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Frozen next-call generation deadline')
                pieces.append(token.text)
        except TimeoutError:
            timed_out = True
        finally:
            stream.close()
        text = ''.join(pieces)
        calls = []
        if not timed_out:
            try:
                calls, _ = parse_native_plan(text, catalog, protocol=protocol)
            except (ValueError, TypeError, KeyError) as exc:
                parse_error = type(exc).__name__
        row = {'id': case['id'], 'source_id': case['source_id'], 'arm': arm,
               'prompt_tokens': len(prompt), 'elapsed_s': time.monotonic() - started,
               'timed_out': timed_out, 'parse_error': parse_error, 'raw_output': text,
               'calls': calls, 'exact_target_call': not timed_out and parse_error is None and calls == case['target_calls']}
        results.append(row)
        with events.open('a') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush()
            os.fsync(f.fileno())
        del cache
        mx.clear_cache()
        print(json.dumps({'completed': len(results), 'total': 14}), flush=True)
assert len(results) == 14
by = {(r['id'], r['arm']): r for r in results}
metrics = {arm: {'exact': sum(r['exact_target_call'] for r in results if r['arm'] == arm),
                'parse_errors': sum(r['parse_error'] is not None for r in results if r['arm'] == arm),
                'timeouts': sum(r['timed_out'] for r in results if r['arm'] == arm)} for arm in ['control', 'candidate']}
regressed = [r['id'] for r in cases if by[r['id'], 'control']['exact_target_call'] and not by[r['id'], 'candidate']['exact_target_call']]
gates = {'additional_exact_calls': metrics['candidate']['exact'] - metrics['control']['exact'] >= 2,
         'no_regression': not regressed,
         'no_added_parse_errors': metrics['candidate']['parse_errors'] <= metrics['control']['parse_errors'],
         'no_added_timeouts': metrics['candidate']['timeouts'] <= metrics['control']['timeouts']}
report = {'time': now(), 'plan': str(planpath), 'plan_sha256': sha(planpath),
          'script_sha256': sha(__file__), 'preflight': str(base / 'research55-cpu-preflight-01.json'),
          'model_manifest_sha256': sha(modelpath / 'run.json'), 'model_files_verified': len(manifest['output_sha256']),
          'pairs': 7, 'independent_sources': 5, 'metrics': metrics, 'regressed': regressed,
          'gates': gates, 'decision': 'prepare-matched-MMR-heldout-agent-test' if all(gates.values()) else 'reject-nextcall-feasibility',
          'events_sha256': sha(events), 'ToolEnv_created': False, 'actual_calls_executed': 0,
          'limitation': 'Selected original-train E5 teacher-forced prefixes with fresh-cache raw MLX generation; not deployment parity, end-to-end agent or competition score.'}
atomic_write(out, report)
print(json.dumps(report, ensure_ascii=False), flush=True)
