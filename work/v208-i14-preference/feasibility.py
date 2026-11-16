"""Count usable same-policy contrast pairs; reuse already-verified I12 labels."""
import collections
import datetime
import hashlib
import json
from pathlib import Path

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rows(p):
    return [json.loads(s) for s in p.read_text().splitlines()]

root = Path('outputs/kaggle/v20-i12-rejection-b-01/collected')
verdict = Path('outputs/handoff/v20/i12-rejection-b-01-verdict')
attempt_path = verdict/'attempts.json'
attempts = json.loads(attempt_path.read_text())
collection = json.loads((root/'collection.json').read_text())
manifest = json.loads(Path('outputs/handoff/v20/g1-manifest-01/manifest.json').read_text())
excluded = set(manifest['excluded_ancestry'])
assert len(attempts) == 400
assert len({(a['id'], a['trial']) for a in attempts}) == 400
grouped = collections.defaultdict(list)
traces = {}
pins = {str(attempt_path):sha(attempt_path),str(root/'collection.json'):sha(root/'collection.json')}
for trial in range(1,5):
    p=root/'probe'/f'trial-{trial}.traces.jsonl'
    assert sha(p) == collection['files_sha256'][str(p.relative_to(root))]
    pins[str(p)]=sha(p)
    for row in rows(p):
        assert row['id'] not in excluded
        traces[row['id'],trial]=row
assert len(traces) == 400
reasons=collections.Counter()
for a in attempts:
    key=a['id'],a['trial']
    assert key in traces
    t=traces[key]
    # Exclude transport/watchdog/runtime censoring as a negative preference.
    uncensored=not t.get('timed_out') and not t.get('execution_error') and not t.get('watchdog_fired')
    if not uncensored:reasons['runtime_or_watchdog']+=1
    if 'replay_matches' not in a:reasons['replay_evidence_missing']+=1
    elif not a['replay_matches']:reasons['replay_mismatch']+=1
    eligible=uncensored and a.get('replay_matches') is True and a.get('score') is not None
    grouped[a['id']].append(dict(trial=a['trial'],accepted=a['accepted'],score=a.get('score'),eligible=eligible))
assert len(grouped) == 100 and all(len(v)==4 for v in grouped.values())
mixed=[]
for parent,group in grouped.items():
    wins=[r['trial'] for r in group if r['accepted'] and r['eligible']]
    losses=[r['trial'] for r in group if not r['accepted'] and r['eligible'] and r['score']<1]
    if wins and losses:mixed.append({'parent':parent,'chosen_trials':wins,'rejected_trials':losses})
report={
    'time':datetime.datetime.now().astimezone().isoformat(),
    'initiative':'I14','status':'PASS_CPU_DIVERSITY' if len(mixed)>=30 else 'FAIL_CPU_DIVERSITY',
    'sources':len(grouped),'attempts':len(attempts),
    'accepted_rollouts':sum(a['accepted'] for a in attempts),
    'all_success_sources':sum(all(a['accepted'] for a in group) for group in grouped.values()),
    'all_failure_sources':sum(not any(a['accepted'] for a in group) for group in grouped.values()),
    'mixed_outcome_sources_before_runtime_filter':sum(any(a['accepted'] for a in g) and not all(a['accepted'] for a in g) for g in grouped.values()),
    'eligible_paired_sources':len(mixed),'minimum_paired_sources':30,
    'excluded_runtime_counts':dict(reasons),'paired_source_ids':[r['parent'] for r in mixed],
    'input_sha256':pins,'gpu_hours_used':0,'new_rollouts':0,
    'decision':'Do not scale existing I12-only same-policy preferences: insufficient distinct paired parents. Preserve G1/I13. Gold-versus-failure or fresh sampling is a different hypothesis and is not authorized by this feasibility result.' if len(mixed)<30 else 'Diversity only; objective/runtime and held-out quality remain unmeasured.'
}
out=Path(__file__).parent/'report.json'
assert not out.exists()
out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['paired_source_ids','input_sha256']}))
