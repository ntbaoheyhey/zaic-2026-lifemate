"""Frozen research49 amendment; encoder-only Mac lock, never an agent qualification."""
import collections
import hashlib
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace
import torch
from transformers import AutoModel, AutoTokenizer
from autopilot_state import now
from diagnose_v10 import selected
from l10_dynamic_fewshot import example_text
from p11_fewshot_policy import PolicyBank
from p11_mmr_quota import MMRQuotaBank
from lifemate.data import make_input, tools_from_catalog
from lifemate.fewshot import FewShotBackend
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

planpath = Path('research/lifemate/v11-p-research49-plan.json')
plan = json.loads(planpath.read_text())
out = Path('outputs/v11-p/research49-semantic-heldout-01.json')
assert not out.exists()
owner = json.loads(Path('outputs/handoff/mac-model.lockdir/owner.json').read_text())
assert owner['session'] == 'P' and owner['job'] == 'v11-p-semantic-heldout-49'
assert owner['pid'] == os.getppid()
state = json.loads(Path('outputs/autopilot-state.json').read_text())
assert not state.get('p2_v5', state).get('user_paused')
weights = Path(plan['model_directory'])
receipt = json.loads((weights / 'download-receipt.json').read_text())
assert receipt['model'] == plan['model'] and receipt['revision'] == plan['revision']
for name, value in receipt['sha256'].items():
    assert digest(weights / name) == value, name
root = Path('../../../Downloads/train+public_test')
rows = selected(root, 'train-heldout')
assert len(rows) == 150
bank = PolicyBank(plan['bank'], policy='quota',
                  calibration='outputs/v11-p/quota-calibration-01.policy.json')
assert bank.empty_threshold is None
mmr = MMRQuotaBank(plan['bank'])
assert mmr.examples == bank.examples
assert not {r['id'] for r in rows} & {r['id'] for r in bank.examples}
assert digest(plan['data']['cached_asr']) == plan['data']['cached_asr_sha256']
transcripts = json.loads(Path(plan['data']['cached_asr']).read_text())
catalog = tools_from_catalog(root, 'train')
examples = {r['id']: r for r in bank.examples}
items, queries = {}, {}
for row in rows:
    for mode in ['gold', 'audio']:
        if mode == 'audio' and row['id'] not in plan['data']['complete_asr_ids']:
            continue
        item = make_input(row, 'train', transcripts if mode == 'audio' else None)
        history = [x['text'] for x in item.get('history', []) if x['role'] == 'user']
        key = (row['id'], mode)
        items[key] = item
        queries[key] = 'query: ' + ' '.join([item['request']] * 2 + history[-2:])
assert len(queries) == 299
docs = {r['id']: 'passage: ' + example_text(r) for r in bank.examples}
torch.set_num_threads(plan['threads'])
torch.set_num_interop_threads(1)
encoder_tokenizer = AutoTokenizer.from_pretrained(weights, local_files_only=True)
encoder = AutoModel.from_pretrained(weights, local_files_only=True,
                                   dtype=torch.float32).to('cpu').eval()
# Tensor header includes512int64 position IDs, which are not trainable weights.
assert sum(p.numel() for p in encoder.parameters()) == 117653760
timings, token_stats = [], collections.Counter()

def encode(texts):
    result = []
    for offset in range(0, len(texts), plan['batch_size']):
        batch = texts[offset:offset + plan['batch_size']]
        lengths = [len(x) for x in encoder_tokenizer(batch, truncation=False)['input_ids']]
        token_stats['inputs'] += len(batch)
        token_stats['truncated_inputs'] += sum(n > 512 for n in lengths)
        token_stats['max_input_tokens'] = max(token_stats['max_input_tokens'], *lengths)
        encoded = encoder_tokenizer(batch, max_length=512, truncation=True,
                                    padding=True, return_tensors='pt')
        started = time.monotonic()
        with torch.inference_mode():
            hidden = encoder(**encoded).last_hidden_state
            mask = encoded['attention_mask'].bool().unsqueeze(-1)
            pooled = hidden.masked_fill(~mask, 0).sum(1) / mask.sum(1)
            vectors = torch.nn.functional.normalize(pooled, p=2, dim=1)
        assert torch.isfinite(vectors).all()
        timings.append(time.monotonic() - started)
        result.append(vectors)
    return torch.cat(result)

doc_ids, query_ids = list(docs), list(queries)
doc_vectors = encode(list(docs.values()))
query_vectors = encode(list(queries.values()))
scores = query_vectors @ doc_vectors.T
assert scores.shape == (299, len(doc_ids))
doc_indices = {rid: i for i, rid in enumerate(doc_ids)}
query_indices = {key: i for i, key in enumerate(query_ids)}
print(json.dumps({'encoded_queries': len(query_ids), 'encoded_docs': len(doc_ids),
                  'elapsed_encoder_batches': sum(timings)}), flush=True)
del encoder

class DenseBank:
    def __init__(self):
        self.examples, self.pin = bank.examples, {**bank.pin, 'semantic_research33': True}
        self.current_key = None
    def candidates(self, item, allowed_tools, source_id):
        assert self.current_key[0] == source_id
        apps = set(item['context']['installed_apps'])
        eligible = [r for r in self.examples
                    if r['id'] != source_id and apps & set(r['apps'])
                    and set(r['tool_names']) <= allowed_tools]
        qi = query_indices[self.current_key]
        ranked = sorted(eligible, key=lambda r: (
            -float(scores[qi, doc_indices[r['id']]]),
            -len(apps & set(r['apps'])), len(set(r['apps']) - apps),
            r['reference_tokens'], r['id']))[:32]
        kept, empty_seen = [], False
        for candidate in ranked:
            if not candidate['actual_calls']:
                if empty_seen:
                    continue
                empty_seen = True
            kept.append(candidate)
        return kept

dense = DenseBank()
llm_tokenizer = AutoTokenizer.from_pretrained('models/v10-d-main-4bit', local_files_only=True)
stub = SimpleNamespace(tokenizer=llm_tokenizer, context_limit=16384, complete=lambda *a, **k: None)
prior = json.loads(Path('outputs/v11-p/research13-mmr-risk-01.json').read_text())
frozen = {(r['id'], r['mode']): r['arms'] for r in prior['details']}
stats = {arm: {mode: collections.Counter() for mode in ['gold', 'audio']}
         for arm in ['quota', 'mmr', 'semantic']}
details, choices = [], {}
for row in rows:
    for mode in ['gold', 'audio']:
        key = (row['id'], mode)
        if key not in items:
            continue
        item = items[key]
        allowed = {n for app in item['context']['installed_apps'].values()
                   for n in app['tools']} | {'sys.ask_missing_info'}
        tools = [{'type': 'function', 'function': {k: catalog[n][k]
                  for k in ('name', 'description', 'parameters', 'returns') if k in catalog[n]}}
                 for n in sorted(allowed) if n in catalog]
        for arm, chosen_bank in [('quota', bank), ('mmr', mmr), ('semantic', dense)]:
            dense.current_key = key
            backend = FewShotBackend(stub, chosen_bank, item, source_id=row['id'], token_budget=2048)
            backend.complete(build_messages(item), 256, time.monotonic() + 60, tools)
            ids = backend.turns[0]['source_ids']
            wanted = {c['name'] for c in row['label']['tool_calls']}
            names = {n for rid in ids for n in examples[rid]['tool_names']}
            empty = sum(not examples[rid]['actual_calls'] for rid in ids)
            assert empty <= 1 and len(ids) <= 3
            if arm in ('quota', 'mmr'):
                prior_arm = 'mmr_quota' if arm == 'mmr' else arm
                assert ids == frozen[key][prior_arm]['ids'], (key, arm)
            values = {'covered_names': len(wanted & names), 'extra_names': len(names - wanted),
                      'empty_demos': empty, 'samples': 1}
            stats[arm][mode].update(values)
            choices[row['id'], mode, arm] = ids
            details.append({'id': row['id'], 'mode': mode, 'arm': arm,
                            'selected_ids': ids, **values,
                            'additional_tokens': backend.turns[0]['additional_tokens']})
stability = {arm: sum(set(choices[rid, 'gold', arm]) != set(choices[rid, 'audio', arm])
                     for rid in plan['data']['complete_asr_ids']) for arm in stats}
comparisons = {}
for reference in ('quota', 'mmr'):
    a, b = stats[reference], stats['semantic']
    comparison = {'gold_covered_names_no_decrease': b['gold']['covered_names'] >= a['gold']['covered_names'],
             'audio_covered_names_strict_increase': b['audio']['covered_names'] > a['audio']['covered_names'],
             'gold_extra_names_no_increase': b['gold']['extra_names'] <= a['gold']['extra_names'],
             'audio_extra_names_no_increase': b['audio']['extra_names'] <= a['audio']['extra_names'],
             'gold_empty_demos_no_increase': b['gold']['empty_demos'] <= a['gold']['empty_demos'],
             'audio_empty_demos_no_increase': b['audio']['empty_demos'] <= a['audio']['empty_demos'],
             'paired_demo_set_change_no_increase': stability['semantic'] <= stability[reference]}
    assert set(comparison) == set(plan['cpu_gate'])
    comparisons[reference] = comparison
gates = {f'{reference}.{key}': value for reference, values in comparisons.items() for key, value in values.items()}
assert len(details) == 897
report = {'time': now(), 'plan': str(planpath), 'plan_sha256': digest(planpath),
          'script_sha256': digest(__file__), 'partition': 'train-heldout',
          'encoder_loaded': True, 'agent_model_loaded': False, 'ToolEnv_created': False,
          'frozen_control_cases_verified': {'quota': 299, 'mmr': 299}, 'weights_receipt': receipt,
          'bank_pin': bank.pin, 'stats': stats, 'stability_set_changed': stability,
          'cpu_gates': gates, 'token_stats': token_stats, 'encoder_batch_seconds': timings,
          'decision': 'queue-agent-after-existing-priorities' if all(gates.values()) else 'reject-CPU',
          'details': details,
          'limitation': 'Old-platform cached ASR; coverage is not agent score. CPU encoder batches are not per-request CUDA latency.'}
atomic_json(out, report)
print(json.dumps({k: v for k, v in report.items() if k not in ['details', 'weights_receipt', 'encoder_batch_seconds']}))
