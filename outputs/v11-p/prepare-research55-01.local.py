import hashlib
import json
import os
import tempfile
from pathlib import Path
from autopilot_state import atomic_write, locked, now

sources = [
    {'url': 'https://arxiv.org/html/2307.03172v3', 'authors': 'Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni, Percy Liang', 'year': 2023,
     'quote': 'query-aware contextualization minimally affects performance trends in the multi-document question answering task',
     'scope': 'Section4.2: positioning helps synthetic key-value retrieval but not general QA; no LifeMate guarantee.'},
    {'url': 'https://arxiv.org/html/2606.16364v2', 'authors': 'Shiyang Chen', 'year': 2026,
     'quote': 'does not yet transfer to a multi-turn loop',
     'scope': 'Single-turn tool-name selection; not an argument-grounding fix. No attention intervention proposed.'},
]
base = Path('outputs/v11-p')
binding = base / 'research51-bill-binding-exposure-01.details.json'
mix = Path('outputs/v11-r5-render-main-e5-01/train-ready.jsonl')
ids = {r['id'] for r in json.loads(binding.read_text())['bindings']}
rows = [r for r in map(json.loads, mix.read_text().splitlines()) if r['id'] in ids]
assert len(rows) == 7 and len({r['source_id'] for r in rows}) == 5
plan = {
    'id': 'P11-Research55', 'created_at': now(),
    'question': 'Does one generic record-binding reminder improve next-call exact correctness on seven already identified original-train binding prefixes, before any end-to-end experiment?',
    'measured_trigger': 'Research54 rules out length truncation in four observed failures; Research51 identifies train-only binding prefixes. Cause remains unknown.',
    'sources': sources,
    'candidate_instruction': 'Trước mỗi tool call phụ thuộc kết quả tra cứu, chọn đúng bản ghi khớp đối tượng và điều kiện của yêu cầu cuối; lấy từng giá trị tham số từ bản ghi đó, không lấy giá trị của bản ghi khác. Không thêm thao tác hoặc gọi lại thao tác đã xong.',
    'intervention': 'Append the single fixed instruction before first system ChatML im_end. Preserve all other prompt bytes, including E5 demonstrations, observed results and generation suffix. No search, tool, repair, overwrite or extra reasoning tokens.',
    'control': 'Frozen main E5 prefix, same main MLX model, greedy seed2026, fresh cache each arm,256tokens,60s diagnostic timeout. Next-call feasibility, NOT current-BEST eligibility.',
    'input': str(mix), 'input_sha256': hashlib.sha256(mix.read_bytes()).hexdigest(),
    'binding_details_sha256': hashlib.sha256(binding.read_bytes()).hexdigest(),
    'selected_ids': [r['id'] for r in rows], 'sources_count': 5, 'pairs': 7,
    'labels_used_for': 'Membership from prior train-only audit and offline scoring; no gold value/tool name in instruction.',
    'cheap_gate': {'minimum_additional_exact_calls': 2, 'maximum_regressed_cases': 0, 'maximum_added_parse_errors': 0, 'maximum_added_timeouts': 0},
    'stop': 'Any cheap gate fails: stop, no rewrite/sweep. Pass requires fresh matched current-MMR train-heldout full trajectories before dev-A or Kaggle; never score this diagnostic as agent gain.',
    'next_agent_gate': 'Train-heldout paired delta>0,CI95lower>0,no added falseempty/timeout; then Mac dev-A gold>=+1,audio delta>0 CIlo>-.5 falseempty<=+2; Kaggle retention before BEST.',
    'max_mac_lock_seconds': 900,
    'priority': 'After semantic49 and R next short ASR slot, shared lock mandatory; CPU preflight first.',
    'status': 'preregistered-before-candidate-inference',
    'limitations': [
        'Seven prefixes from five original-train sources; selected diagnostic, not generalization.',
        'Baseline already says preserve values/read results; reminder may be redundant or induce repeat calls.',
        'Literature motivates testing, not exact instruction or causal explanation.',
        'Do not modify R recipe or start full training.',
    ],
}
p = Path('research/lifemate/v11-p-research55-plan.json')
assert not p.exists()
atomic_write(p, plan)
with locked('research/lifemate/p-sources.jsonl'):
    with Path('research/lifemate/p-sources.jsonl').open('a') as f:
        f.write(json.dumps({'time': now(), 'action': 'search-and-primary-open-completed',
            'query': 'LLM tool calling argument grounding tool responses evidence prompt repeated observation lost in middle paper',
            'opened': ['https://arxiv.org/abs/2307.03172', 'https://arxiv.org/abs/2606.16364'] + [s['url'] for s in sources],
            'find': 'Query-Aware', 'sources': sources, 'excluded': 'Withdrawn CoPE not used; secondary summaries not evidence', 'plan': str(p)}, ensure_ascii=False) + '\n')
entries = [
    {'id': 'P11-214', 'time': now(), 'claim': 'Rstep8 full150 matches control24.6141414,delta0 CI[0,0],gateFAIL,as step4. No new finetune qualifies. P49waiter launched after R-owned score and free Mac; downloading pinned semantic encoder, no agent model.', 'evidence': ['outputs/v11-r5-step8-h150-comparison-01.json', 'outputs/v11-p/research49-wait-01.json'], 'status': 'confirmed'},
    {'id': 'P11-215', 'time': now(), 'claim': 'Preregister Research55 one generic record-binding instruction; cheap paired nextcall probe7original-train prefixes/5sources,control frozenE5. Literature motivates testing,not cause/gain. FreshMMR heldouttrajectory gate required after feasibility pass. No inference/runtime change. Initial prepare syntax error executed nothing; corrected.', 'evidence': str(p), 'status': 'hypothesis'},
]
with locked('research/lifemate/P-FINDINGS.jsonl'):
    p = Path('research/lifemate/P-FINDINGS.jsonl')
    existing = {json.loads(x)['id'] for x in p.read_text().splitlines()}
    assert not existing & {e['id'] for e in entries}
    with p.open('a') as f:
        for entry in entries:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
p = Path('research/lifemate/P-NOW.md')
with locked(p):
    text = p.read_text().replace(
        '- Rstep4 COMPLETE150:24,6141414=control,delta0 CI[0,0],gateFAIL; R đang chấm fixedstep8 PID23247,deadline20:30:59VN.',
        '- Rstep4/8 COMPLETE150:đều24,6141414=control,delta0 CI[0,0],gateFAIL. P49waiter34414/runner34415 đang tải encoder pinned; chưa agent.',
    ).replace(
        '- Research55 đang hỏi: nhắc liên kết argument với đúng kết quả tool có căn cứ nào và thử train-only thế nào (<=45phút); chưa sửa prompt. Semantic49 giữnguyêncandidate33,',
        '- Research55 khóa7prefix/5nguồn train,1nhắc binding; CPUpreflight rồi chờ RlượtASR,khôngsweep/khôngsuyđiểm. Semantic49 giữnguyêncandidate33,',
    ).replace('chưa tải/nạp; runner49 syntaxPASS. SauP5/Docker vàRheldoutstep8,khóa<=15phút.', 'đang tải; khóa<=15phút sauP5/Docker/R8.')
    assert len(text.splitlines()) <= 30
    fd, temporary = tempfile.mkstemp(dir=p.parent, prefix='.' + p.name)
    with os.fdopen(fd, 'w') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, p)
print('P11-214/215 saved; Research55 frozen7prefixes/5sources; no probe inference.')
