import hashlib, json, sys
from collections import Counter
from pathlib import Path
sys.path[:0] = ['src', 'scripts']
from autopilot_state import atomic_write, now
from lifemate.data import read_jsonl

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

plan = Path('research/lifemate/v11-p-research30-plan.json')
metrics, traces, pins = {}, {}, {}
for mode in ['gold', 'audio']:
    for arm in ['bm25', 'quota', 'anchor']:
        suffix = '02' if (arm, mode) == ('bm25', 'audio') else '01'
        path = Path(f'outputs/v11-p/v11-p-main-{arm}-{mode}152-{suffix}.score.json')
        report = json.loads(path.read_text()); pins[str(path)] = sha(path)
        dp = path.with_suffix('.details.json')
        if not dp.exists(): dp = path.with_name(path.stem + '-details.json')
        details = json.loads(dp.read_text()); pins[str(dp)] = sha(dp)
        for label in ['control', 'candidate']:
            key = (mode, 'e5' if label == 'control' else arm)
            pred = Path(report[label]); runpath = pred.with_suffix('.run.json')
            run = json.loads(runpath.read_text())
            assert report['source_verified'] and run['status'] == 'complete' and run['samples'] == 152
            assert sha(pred) == report['prediction_sha256'][label]
            assert sha(runpath) == report['run_sha256'][label]
            values = {r['id']: r for r in details[label]['details']}
            if key in metrics: assert metrics[key] == values
            metrics[key] = values
            tracepath = pred.with_suffix('.traces.jsonl')
            traces[key] = {r['id']: r for r in read_jsonl(tracepath)}
            pins[str(tracepath)] = sha(tracepath)
ids = set(metrics[('gold', 'e5')])
assert len(ids) == 152 and all(set(v) == ids for v in [*metrics.values(), *traces.values()])
empty = {k: {sid for sid, d in v.items() if d['gold_calls'] > 0 and d['predicted_calls'] == 0} for k, v in metrics.items()}
cases, counts = [], {}
for key, sids in empty.items():
    mechanisms = Counter()
    for sid in sorted(sids):
        t = traces[key][sid]
        generated = [e for e in t['trace'] if 'model_output' in e]
        rejected = [e for e in t['trace'] if 'validation_error' in e]
        blank = bool(generated) and generated[-1].get('model_output') == '' and generated[-1].get('finish_reason') == 'stop'
        mechanism = 'immediate_empty_eos' if blank and len(generated) == 1 and not rejected else 'empty_eos_after_rejection' if blank and rejected else 'other_empty'
        mechanisms[mechanism] += 1
        cases.append({'mode': key[0], 'arm': key[1], 'id': sid, 'mechanism': mechanism})
    counts['-'.join(key)] = {'false_empty': len(sids), 'mechanisms': dict(mechanisms)}
arms = ['e5', 'bm25', 'quota', 'anchor']; overlap = {}
for mode in ['gold', 'audio']:
    groups = Counter(tuple(a for a in arms if sid in empty[(mode, a)]) for sid in sorted(ids))
    union = set.union(*(empty[(mode, a)] for a in arms))
    common = set.intersection(*(empty[(mode, a)] for a in arms))
    retrieval = set.intersection(*(empty[(mode, a)] for a in arms[1:]))
    base = empty[(mode, 'e5')]
    rescued = {}
    for arm in arms[1:]:
        exited = base - empty[(mode, arm)]
        rescued[arm] = {'baseline_falseempty_now_nonempty': len(exited), 'positive_score': sum(metrics[(mode, arm)][sid]['score_with_recorded_timeouts'] > 0 for sid in exited), 'full_score': sum(metrics[(mode, arm)][sid]['score_with_recorded_timeouts'] == 1 for sid in exited), 'new_falseempty': len(empty[(mode, arm)] - base)}
    overlap[mode] = {'union': len(union), 'common_all4': len(common), 'common_retrieval3': len(retrieval), 'patterns': [{'arms': list(k), 'samples': v} for k,v in sorted(groups.items()) if k], 'baseline_rescues': rescued}
transitions = {arm: {'both_modes': len(empty[('gold',arm)] & empty[('audio',arm)]), 'audio_only': len(empty[('audio',arm)] - empty[('gold',arm)]), 'gold_only': len(empty[('gold',arm)] - empty[('audio',arm)])} for arm in arms}
out = Path('outputs/v11-p/research30-empty-overlap-01.json'); assert not out.exists()
result = {'time': now(), 'plan_sha256': sha(plan), 'script_sha256': sha(__file__), 'inputs_sha256': pins, 'samples': 152, 'counts': counts, 'overlap': overlap, 'gold_audio_transitions': transitions, 'common_all8': len(set.intersection(*empty.values())), 'model_loaded': False, 'ToolEnv_created': False, 'limitations': ['Descriptive complete-run outcomes; no causal attribution, threshold changes or tuning on dev-A.', 'An empty-to-nonempty transition need not produce a correct tool action; score rescue is reported separately.', 'No new arm or partial P4 scoring.']}
atomic_write(out, result); atomic_write(out.with_suffix('.details.json'), cases)
print(json.dumps({k: result[k] for k in ['counts', 'overlap', 'gold_audio_transitions', 'common_all8']}))
