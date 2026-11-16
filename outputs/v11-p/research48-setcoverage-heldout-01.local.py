"""One frozen CPU selection experiment; labels never enter either selector."""
import collections
import json
import time
from pathlib import Path
from types import SimpleNamespace
from transformers import AutoTokenizer
from autopilot_state import atomic_write, now
from cuda_latency import digest
from diagnose_v10 import selected
from l10_dynamic_fewshot import terms
from p11_mmr_quota import MMRQuotaBank
from lifemate.data import make_input, tools_from_catalog
from lifemate.fewshot import FewShotBackend, inject
from lifemate.native_agent import build_messages


class SetCoverageBackend(FewShotBackend):
    def complete(self, messages, max_tokens, deadline, tools=None):
        if self.selected is None:
            base = self.token_count(messages, tools)
            limit = self.backend.context_limit - max_tokens
            allowed = {tool['function']['name'] for tool in tools or []}
            pool = self.bank.candidates(self.item, allowed, self.source_id)
            order = {row['id']: index for index, row in enumerate(pool)}
            history = [x['text'] for x in self.item.get('history', []) if x['role'] == 'user']
            query = collections.Counter(terms(' '.join([self.item['request']] * 2 + history[-2:])))
            contributions = {
                row['id']: {term: self.bank.score(collections.Counter({term: count}), row)
                            for term, count in query.items()}
                for row in pool
            }
            for row in pool:
                assert abs(sum(contributions[row['id']].values()) - self.bank.score(query, row)) < 1e-9
                assert all(value >= 0 for value in contributions[row['id']].values())
            cover, chosen = {}, []
            while pool and len(chosen) < 3:
                def gain(row):
                    return sum(max(value - cover.get(term, 0), 0)
                               for term, value in contributions[row['id']].items())
                ranked = sorted(pool, key=lambda row: (-gain(row), order[row['id']]))
                if cover and gain(ranked[0]) <= 0:
                    cover = {}
                    ranked = sorted(pool, key=lambda row: (-gain(row), order[row['id']]))
                picked = None
                for row in ranked:
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Set-coverage tokenization deadline')
                    count = self.token_count(inject(messages, [*chosen, row]), tools)
                    if count <= limit and count - base <= self.token_budget:
                        picked = row
                        break
                if picked is None:
                    break
                chosen.append(picked)
                pool.remove(picked)
                for term, value in contributions[picked['id']].items():
                    cover[term] = max(cover.get(term, 0), value)
            self.selected = chosen if len(chosen) >= 2 else []
        return super().complete(messages, max_tokens, deadline, tools)


planpath = Path('research/lifemate/v11-p-research48-plan.json')
plan = json.loads(planpath.read_text())
out = Path('outputs/v11-p/research48-setcoverage-heldout-01.json')
assert not out.exists()
assert not json.loads(Path('outputs/autopilot-state.json').read_text())['user_paused']
root = Path('../../../Downloads/train+public_test')
rows = selected(root, 'train-heldout')
assert len(rows) == 150
catalog = tools_from_catalog(root, 'train')
priorfile = Path('outputs/v11-p/research13-mmr-risk-01.json')
prior = json.loads(priorfile.read_text())
frozen = {(r['id'], r['mode']): r['arms']['mmr_quota'] for r in prior['details']}
oldplan = json.loads(Path('research/lifemate/v11-p-research33-plan.json').read_text())
assert digest(oldplan['data']['cached_asr']) == oldplan['data']['cached_asr_sha256']
transcripts = json.loads(Path(oldplan['data']['cached_asr']).read_text())
bank = MMRQuotaBank('outputs/e5-fewshot-bank-v4-02')
examples = {r['id']: r for r in bank.examples}
assert not set(examples) & {r['id'] for r in rows}
tokenizer = AutoTokenizer.from_pretrained('models/v10-d-main-4bit', local_files_only=True)
stub = SimpleNamespace(tokenizer=tokenizer, context_limit=16384, complete=lambda *a, **k: None)
stats = {arm: {mode: collections.Counter() for mode in ['gold', 'audio']} for arm in ['mmr', 'setcoverage']}
details, choices, elapsed = [], {}, {arm: [] for arm in stats}
for index, row in enumerate(rows, 1):
    for mode in ['gold', 'audio']:
        if (row['id'], mode) not in frozen:
            continue
        item = make_input(row, 'train', transcripts if mode == 'audio' else None)
        allowed = {n for app in item['context']['installed_apps'].values() for n in app['tools']} | {'sys.ask_missing_info'}
        tools = [{'type': 'function', 'function': {k: catalog[n][k] for k in ('name', 'description', 'parameters', 'returns') if k in catalog[n]}} for n in sorted(allowed) if n in catalog]
        for arm, factory in [('mmr', FewShotBackend), ('setcoverage', SetCoverageBackend)]:
            backend = factory(stub, bank, item, source_id=row['id'], token_budget=2048)
            started = time.monotonic()
            backend.complete(build_messages(item), 256, started + 60, tools)
            seconds = time.monotonic() - started
            elapsed[arm].append(seconds)
            turn = backend.turns[0]
            ids = turn['source_ids']
            assert len(ids) <= 3 and len(ids) != 1 and turn['additional_tokens'] <= 2048
            assert sum(not examples[rid]['actual_calls'] for rid in ids) <= 1
            if arm == 'mmr':
                assert ids == frozen[row['id'], mode]['ids'], (row['id'], mode)
            # Labels are accessed only after final demonstration choices are fixed.
            wanted = {c['name'] for c in row['label']['tool_calls']}
            names = {n for rid in ids for n in examples[rid]['tool_names']}
            values = {'samples': 1, 'covered_names': len(names & wanted), 'extra_names': len(names - wanted),
                      'empty_demos': sum(not examples[rid]['actual_calls'] for rid in ids),
                      'zero_coverage_nonempty': int(bool(wanted) and not names & wanted)}
            stats[arm][mode].update(values)
            choices[row['id'], mode, arm] = ids
            details.append({'id': row['id'], 'mode': mode, 'arm': arm, 'ids': ids,
                            'additional_tokens': turn['additional_tokens'], 'seconds': seconds, **values})
    if index % 25 == 0:
        print(json.dumps({'completed_sources': index}), flush=True)
assert len(details) == 598
stability = {arm: sum(set(choices[rid, 'gold', arm]) != set(choices[rid, 'audio', arm]) for rid in oldplan['data']['complete_asr_ids']) for arm in stats}
gates = {}
for mode in ['gold', 'audio']:
    control, candidate = stats['mmr'][mode], stats['setcoverage'][mode]
    assert control['covered_names'] == prior['stats']['mmr_quota'][mode]['covered_names']
    assert control['extra_names'] == prior['stats']['mmr_quota'][mode]['extra_names']
    gates[mode + '_covered_names_strict_increase'] = candidate['covered_names'] > control['covered_names']
    for key in ['extra_names', 'empty_demos', 'zero_coverage_nonempty']:
        gates[mode + '_' + key + '_no_increase'] = candidate[key] <= control[key]
gates['gold_audio_demo_set_change_no_increase'] = stability['setcoverage'] <= stability['mmr']
assert set(gates) == set(plan['cpu_gate'])
def times(values):
    values = sorted(values)
    return {'p50_ms': values[len(values)//2] * 1000, 'p95_ms': values[int(0.95*(len(values)-1))] * 1000, 'max_ms': max(values)*1000}
result = {'time': now(), 'plan': str(planpath), 'plan_sha256': digest(planpath), 'script_sha256': digest(__file__),
          'prior_control_sha256': digest(priorfile), 'control_choices_verified': 299,
          'partition': 'train-heldout', 'model_loaded': False, 'ToolEnv_created': False,
          'bank_pin': bank.pin, 'stats': stats, 'stability_set_changed': stability,
          'cpu_gates': gates, 'host_cpu_timing': {k: times(v) for k, v in elapsed.items()},
          'decision': 'queue-matched-MMR-agent-screen' if all(gates.values()) else 'reject-CPU',
          'limitation': 'Old-ASR cache and tool-name exposure only; no agent quality, GPU timing or causal gain claim.'}
atomic_write(out, result)
atomic_write(out.with_suffix('.details.json'), details)
print(json.dumps(result), flush=True)
