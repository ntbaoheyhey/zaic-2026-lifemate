import json
import os
from pathlib import Path

from autopilot_state import locked, now
from lifemate.run_io import atomic_bytes, atomic_json

stamp = now()
source = {
    'time': stamp,
    'question': 'R32: can intermediate observation checks find read-only false successes before synthetic SFT?',
    'query': 'ToolSandbox stateful tool evaluation intermediate milestones insufficient final state 2024 Apple; opened Apple primary research page',
    'url': 'https://machinelearning.apple.com/research/toolsandbox-stateful-conversational-llm-benchmark',
    'authors': 'Jiarui Lu et al., Apple',
    'year': '2024 preprint / NAACL2025',
    'quote': 'a dynamic evaluation strategy for intermediate and final milestones over an arbitrary trajectory',
    'scope': 'Source motivates observation audit; it does not validate a LifeMate rejection rule.',
}
entries = [
    {'id': 'R11-0159', 'time': stamp,
     'claim': 'Resumed control02 actual runtime19source hashes and model metadata match original118. Expanded R3 exact-runtime renderer02 output SHA equals unpinned01:427trajectories/1188pairs/34empty. No inference rerun or model gain claimed.',
     'evidence': ['outputs/v11-r5-main-h150-remaining32-e5-30s-02.run.json', 'outputs/v11-r5-main-h150-e5-30s-01.run.json', 'outputs/v11-r3-expanded-render-e5-02/report.json', 'outputs/v11-r3-expanded-render-e5-01/report.json'], 'status': 'confirmed'},
    {'id': 'R11-0160', 'time': stamp,
     'claim': 'R32 hypothesis: compare intermediate read observations with replayed exact-gold controls on TRAIN to flag empty-result false successes. Audit all562 precuration trajectories; reviewed13reject/107accept non-gold labels serve as fixed evidence,not inference rules. No automatic blanket empty rejection.',
     'evidence': [source, 'outputs/v11-r3-expanded-curated-01/report.json'], 'status': 'hypothesis'},
]
for path, items in [(Path('research/lifemate/r-sources.jsonl'), [source]), (Path('research/lifemate/R-FINDINGS.jsonl'), entries)]:
    with locked(path):
        existing = [json.loads(line) for line in path.read_text().splitlines()]
        assert not any(item.get('id') and any(row.get('id') == item['id'] for row in existing) for item in items)
        with path.open('a') as handle:
            for item in items:
                handle.write(json.dumps(item, ensure_ascii=False) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
path = Path('research/lifemate/R-NOW.md')
with locked(path):
    lines = path.read_text().splitlines()
    lines[0] = '# R-NOW — v11 ACTIVE — ' + stamp
    lines = [('- Control02 RUNNING; actual19source+modelmetadata exact118. R3render02=01SHA;427trajectories/1188pairs/34empty,not used in fixedpilot.' if line.startswith('- Control resume plan02') else line) for line in lines]
    assert len(lines) <= 30
    atomic_bytes(path, ('\n'.join(lines) + '\n').encode())
plan = {'time': stamp, 'id': 'R32', 'question': source['question'], 'source': source,
        'control': 'Exact gold calls replayed per TRAIN source in independent ToolEnv; exclude heldout/dev.',
        'candidate': 'Review flag if a read observation has empty collections absent from gold counterpart; exploratory diagnostic only.',
        'data': 'All562 unique fullsuccess trajectories before existing semantic curation.',
        'gate': 'Detect measured empty-camera false success; report false flags on442exactgold/107reviewedaccept and misses on13reviewedreject; keep only as triage, never autonomous rejection.',
        'budget': 'CPU only,45minutes, no inference or training changes.'}
path = Path('outputs/v11-r32-observation-audit-plan-01.json')
assert not path.exists()
atomic_json(path, plan)
print('Saved findings159/160 and R32plan; state lines', len(lines))
