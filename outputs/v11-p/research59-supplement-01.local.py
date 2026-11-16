import hashlib
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from autopilot_state import atomic_write, locked, now

base = Path('outputs/v11-p/research59-r3-pool-01.json')
report = json.loads(base.read_text())
out = Path('outputs/v11-p/research59-multicall-supplement-01.json')
assert not out.exists()
rows = [x for x in report['details'] if x['category'] == 'changed_action_multiset' and not x['single_call_changes']]
assert len(rows) == 3
trajectories = {}
for path in ['outputs/v11-r5-main-trajectories-01/trajectories.jsonl', 'outputs/v11-r3-expanded-curated-01/trajectories.jsonl']:
    p = Path(path)
    assert hashlib.sha256(p.read_bytes()).hexdigest() == report['verified_input_sha256'][path]
    for line in p.read_text().splitlines():
        r = json.loads(line)
        trajectories[r['id']] = r
changes = []
for r in rows:
    a, b = trajectories[r['control_trajectory']], trajectories[r['r3_trajectory']]
    assert a['item'] == b['item'] and a['replay_hash'] == b['replay_hash']
    aa = {s['action']['name']: s['action']['arguments'] for s in a['steps']}
    bb = {s['action']['name']: s['action']['arguments'] for s in b['steps']}
    assert len(aa) == len(a['steps']) and len(bb) == len(b['steps']) and aa.keys() == bb.keys()
    delta = []
    for name, old in aa.items():
        new = bb[name]
        assert old.keys() == new.keys()
        for key in old:
            if old[key] != new[key]:
                assert isinstance(old[key], str) and isinstance(new[key], str)
                delta.append({'tool': name, 'field': key, 'kind': 'other_text'})
    assert {(x['tool'], x['field']) for x in delta} == {('email.create_draft', 'body'), ('tasks.add', 'title')}
    changes.append({'source_id': r['source_id'], 'r3_trajectory': r['r3_trajectory'], 'changes': delta, 'all_other_actions_and_arguments_identical': True})
combined = Counter(report['all_changed_fields'])
for x in changes:
    combined.update(v['tool'] + '.' + v['field'] for v in x['changes'])
summary = {'matched_trajectories': 90, 'sources': 60, 'same_tool_multiset': 90, 'identical_action_sequence': 1, 'reorder_only': 6, 'changed_text_arguments': 83, 'changed_field_occurrences': sum(combined.values()), 'unclassified_changes': 0, 'changed_numeric_fields': 0, 'changed_id_fields': 0, 'changed_date_fields': 0}
atomic_write(out, {'time': now(), 'source_report': str(base), 'source_report_sha256': hashlib.sha256(base.read_bytes()).hexdigest(), 'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'details': changes, 'summary': summary, 'all_changed_fields': dict(combined), 'limitations': report['limitations'] + ['No inference about all R3/R4 data or semantic correctness of textual variations'], 'model_loaded': False, 'R_files_modified': False})
findings = Path('research/lifemate/P-FINDINGS.jsonl')
event = {'id': 'P11-227', 'time': now(), 'claim': 'Research59 CPU audit of90 historical-E5 novel trajectories/60sources matched to main: all90 have identical tool multisets;1identical,6reorder-only,83text-argument changes. Supplement resolves3multi-call cases as email body plus task title:96changedfield occurrences total,0numeric/date/IDfield changes. Not allR3/R4,semantic or agent gain; no training/Rmutation. Initial inline syntax error executed nothing; corrected with standalone script.', 'evidence': [str(base), str(out)], 'status': 'confirmed'}
with locked(findings):
    assert not any(json.loads(x)['id'] == event['id'] for x in findings.read_text().splitlines())
    with findings.open('a') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
cp = Path('outputs/handoff/candidates.json')
with locked(cp):
    d = json.loads(cp.read_text())
    d['P_v11']['r31_pool_review'] = {'time': now(), 'report': str(base), 'supplement': str(out), 'same_tool_multiset_trajectories': 90, 'source_count': 60, 'changed_text_argument_trajectories': 83, 'reorder_only': 6, 'identical': 1, 'changed_numeric_date_id_fields': 0, 'scope': 'Historical E5 novel source-matched90 only; not all expandedR3/R4. Textual/order diversification, not new toolset or record-binding targets. No recipe/sampler/job change or pilot request.'}
    d['updated_at'] = now()
    atomic_write(cp, d)
p = Path('research/lifemate/P-NOW.md')
with locked(p):
    text = p.read_text().replace('đĩa429GiB', 'đĩa428GiB')
    text = text.replace('part000 đã streamSHA PASS; cell224 tiếp tục1..136', '67/137parts streamSHA PASS21:25; cell224 tiếp tục phần còn lại')
    text = text.replace('Research59 CPU:toànbộ90R3trajectory/60nguồn cóđổi toolset/ID/số không,hayđiềukiệnghép chỉgiữtext? Khôngđổi blockR31/sampler/job. Research58 đãgiao P_v11.', 'Research59 COMPLETE90trajectory/60nguồn:cùngtoolset90/90,83đổitext/6reorder/1giống;96fieldchanges,0numeric/date/ID. P11-227,P_v11.r31_pool_review;khôngmởpilot/sửarecipeR.')
    assert len(text.splitlines()) <= 30
    fd, temporary = tempfile.mkstemp(prefix='.' + p.name, dir=p.parent)
    with os.fdopen(fd, 'w') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporary, p)
print(json.dumps({'supplement': str(out), 'finding': event['id'], 'summary': summary}))
