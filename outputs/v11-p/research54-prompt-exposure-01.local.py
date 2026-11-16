"""Reconstruct four recorded simple prefixes; no model, ToolEnv, or new action."""
import copy
import hashlib
import json
from pathlib import Path

from transformers import AutoTokenizer
from autopilot_state import atomic_write, now
from cuda_latency import digest
from lifemate.data import make_input, read_jsonl, select_rows, tools_from_catalog
from lifemate.fewshot import inject
from lifemate.native_agent import build_messages, native_protocol, parse_native_plan

base = Path('outputs/v11-p')
out = base / 'research54-prompt-exposure-01.json'
assert not out.exists()
planfile = Path('research/lifemate/v11-p-research54-plan.json')
plan = json.loads(planfile.read_text())
job = Path('outputs/kaggle/v11-p-retrieval-a152-01')
package = Path('outputs/release/pipeline-03/package')
metadata = json.loads((job / 'results/package.json').read_text())
paths = ['src/lifemate/native_agent.py', 'src/lifemate/fewshot.py',
         'src/lifemate/backends.py', 'src/lifemate/data.py',
         'models/llm/tokenizer.json', 'models/llm/tokenizer_config.json',
         'models/llm/chat_template.jinja', 'data/fewshot/examples.jsonl',
         'data/fewshot/manifest.json']
verified = {}
for relative in paths:
    verified[relative] = digest(package / relative)
    assert verified[relative] == metadata['files_sha256'][relative], relative
import lifemate.native_agent
assert Path(lifemate.native_agent.__file__).resolve() == (package / 'src/lifemate/native_agent.py').resolve()
priorpath = base / 'research50-argument-grounding-01.details.json'
records = [r for r in json.loads(priorpath.read_text())['records']
           if r['gold_in_prior_tool_results']]
assert len(records) == 4 and len({r['id'] for r in records}) == 4
tracepath = job / 'results/paired-retrieval/audio152-main-mmr-quota.traces.jsonl'
predpath = job / 'results/paired-retrieval/audio152-main-mmr-quota.jsonl'
traces = {r['id']: r for r in read_jsonl(tracepath)}
preds = {r['id']: r for r in read_jsonl(predpath)}
root = Path('../../../Downloads/train+public_test')
rows = {r['id']: r for r in select_rows(root, 'train', 'outputs/dev-ab.json', 'dev-A')}
catalog = tools_from_catalog(root, 'train')
examples = {r['id']: r for r in read_jsonl(package / 'data/fewshot/examples.jsonl')}
tokenizer = AutoTokenizer.from_pretrained(package / 'models/llm', local_files_only=True)
protocol = native_protocol(tokenizer.chat_template)
results, checks = [], []

def scalar_match(tree, value):
    if isinstance(tree, dict):
        return any(scalar_match(v, value) for v in tree.values())
    if isinstance(tree, list):
        return any(scalar_match(v, value) for v in tree)
    return type(tree) is type(value) and tree == value

for record in records:
    sid = record['id']
    row, trace = rows[sid], traces[sid]
    assert preds[sid]['tool_calls'][record['call_index']]['name'] == record['tool']
    asr = {s['audio']: s['text'] for s in trace['asr_segments']}
    item = make_input(row, 'train', asr)
    messages = build_messages(item)
    allowed = {n for app in item['context']['installed_apps'].values() for n in app['tools']} | {'sys.ask_missing_info'}
    tools = [{'type': 'function', 'function': {k: catalog[n][k] for k in ('name', 'description', 'parameters', 'returns') if k in catalog[n]}}
             for n in sorted(allowed) if n in catalog]
    calls = 0
    seen_steps = set()
    for event in trace['trace']:
        if 'model_output' not in event:
            break
        step = event['step']
        assert step not in seen_steps, 'Only single-event simple prefixes are admitted'
        seen_steps.add(step)
        fs = trace['fewshot']['turns'][step]
        prompt = inject(messages, [examples[rid] for rid in fs['source_ids']])
        kwargs = dict(tools=tools, add_generation_prompt=True, enable_thinking=False)
        tokens = tokenizer.apply_chat_template(prompt, tokenize=True, return_dict=False, **kwargs)
        assert isinstance(tokens, list) and isinstance(tokens[0], int)
        assert len(tokens) == event['prompt_tokens'] == fs['prompt_tokens'], (sid, step, len(tokens), event['prompt_tokens'])
        assert len(tokens) + 256 <= 16384
        rendered = tokenizer.apply_chat_template(prompt, tokenize=False, **kwargs)
        checks.append({'id': sid, 'step': step, 'tokens': len(tokens),
                       'recorded_tokens': event['prompt_tokens'],
                       'prompt_sha256': hashlib.sha256(rendered.encode()).hexdigest(),
                       'fewshot_ids': fs['source_ids']})
        if 'executed' not in event:
            assert event.get('final_text')
            break
        assert not any(k in event for k in ('validation_error', 'repeated_call_blocked', 'error', 'not_executed'))
        parsed, preamble = parse_native_plan(event['model_output'], catalog, protocol=protocol)
        assert len(parsed) == 1 and parsed[0] == event['executed']
        assert event['proposal_index'] == 0 and event['executed_call_count'] == calls + 1
        assert preds[sid]['tool_calls'][calls] == event['executed']
        if calls == record['call_index']:
            prior_tools = [json.loads(m['content']) for m in messages if m['role'] == 'tool']
            gold_rendered = scalar_match(prior_tools, record['gold'])
            predicted_rendered = scalar_match(prior_tools, record['predicted'])
            assert gold_rendered
            assert str(record['gold']) in rendered
            results.append({'id': sid, 'step': step, 'call_index': calls,
                            'tool': record['tool'], 'field': record['key'],
                            'gold_value_in_prior_role_tool': gold_rendered,
                            'gold_literal_in_rendered_prompt': True,
                            'predicted_value_in_prior_role_tool': predicted_rendered,
                            'prompt_tokens': len(tokens),
                            'context_headroom_after_generation_reserve': 16384 - 256 - len(tokens),
                            'prompt_sha256': hashlib.sha256(rendered.encode()).hexdigest(),
                            'request_is_recorded_asr': True})
        call_id = f'call_{step}_0'
        messages.append({'role': 'assistant', 'content': preamble,
                         'tool_calls': [{'id': call_id, 'type': 'function', 'function': copy.deepcopy(parsed[0])}]})
        messages.append({'role': 'tool', 'name': parsed[0]['name'], 'tool_call_id': call_id,
                         'content': json.dumps(event['result'], ensure_ascii=False, separators=(',', ':'))})
        calls += 1
assert len(results) == len(records)
report = {'time': now(), 'plan': str(planfile), 'plan_sha256': digest(planfile),
          'script_sha256': digest(__file__), 'input_sha256': {str(p): digest(p) for p in (priorpath, tracepath, predpath)},
          'verified_frozen_files': verified, 'cases': len(results),
          'prompt_token_count_matches': len(checks), 'gold_exposure_confirmed': sum(r['gold_value_in_prior_role_tool'] for r in results),
          'candidate_model_loaded': False, 'ToolEnv_created': False, 'actual_calls_executed': 0,
          'minimum_target_context_headroom': min(r['context_headroom_after_generation_reserve'] for r in results),
          'results': results, 'prompt_checks': checks,
          'interpretation': 'For these four simple observed prefixes, gold evidence survives exact-source serialization with matched recorded token counts; no length truncation in the verified backend path. This does not establish attention, binding/ASR causality, score recovery or a fix.'}
atomic_write(out, report)
print(json.dumps({k: report[k] for k in ('cases', 'prompt_token_count_matches', 'gold_exposure_confirmed', 'minimum_target_context_headroom', 'candidate_model_loaded', 'ToolEnv_created')}))
