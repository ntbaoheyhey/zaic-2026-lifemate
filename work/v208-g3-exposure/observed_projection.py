"""CPU-only timing projection from saved training logs and cached lengths."""
import datetime
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import nnls

paths = {
    'g1_lengths': Path('outputs/handoff/v20/g1-manifest-01/G0-B-lengths.jsonl'),
    'g3_lengths': Path('outputs/handoff/v20/g3-candidate-04/G0-B-lengths.jsonl'),
    'steps': Path('outputs/kaggle/v20-g1-b-02/collected/fit/steps.jsonl'),
    'training': Path('outputs/kaggle/v20-g1-b-02/collected/fit/training.json'),
    'collection': Path('outputs/kaggle/v20-g1-b-02/collected/collection.json'),
}
def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]
g1, g3, steps = (lines(paths[k]) for k in ['g1_lengths', 'g3_lengths', 'steps'])
train = json.loads(paths['training'].read_text())
by_id = {r['id']: r for r in g1}
assert len(by_id) == len(g1) == len(steps) == 3267
assert len(g3) == 6980 and len({r['id'] for r in g3}) == 6980
assert set(by_id) == {r['source'] for r in steps}
assert [s['attempt'] for s in steps] == list(range(1, len(steps) + 1))
assert all(s['epoch'] == 1 for s in steps)
ordered = [by_id[s['source']] for s in steps]
y = np.diff([0] + [s['seconds'] for s in steps])
assert np.isfinite(y).all() and (y > 0).all()

def features(rows, kind):
    token = np.array([r['tokens'] for r in rows]) / 1000
    target = np.array([r['supervised'] for r in rows]) / 1000
    values = [np.ones(len(rows)), token]
    if kind == 'quadratic_length_target':
        values += [token ** 2, target]
    return np.stack(values, axis=1)

eligible = np.arange(len(steps)) >= 10
hash_validation = np.array([int(hashlib.sha256(r['source'].encode()).hexdigest()[:8], 16) % 5 == 0 for r in steps])
chronological_validation = np.arange(len(steps)) >= int(0.8 * len(steps))
models = []
for name in ['linear_length', 'quadratic_length_target']:
    X, X3 = features(ordered, name), features(g3, name)
    validations = []
    for split_name, valid in [('source_hash_20pct', hash_validation), ('last_20pct', chronological_validation)]:
        test, fit = eligible & valid, eligible & ~valid
        beta, _ = nnls(X[fit], y[fit])
        pred = X[test] @ beta
        validations.append({
            'split': split_name,
            'train_steps': int(fit.sum()), 'held_back_steps': int(test.sum()),
            'held_back_total_relative_error': float(pred.sum() / y[test].sum() - 1),
            'held_back_mae_seconds': float(np.abs(pred-y[test]).mean()),
        })
    beta, _ = nnls(X[eligible], y[eligible])
    g3_step_seconds = float((X3 @ beta).sum())
    start_extra = float(max(0, (y[~eligible] - X[~eligible] @ beta).sum()))
    save_extra = float(max(0, train['seconds'] - steps[-1]['seconds']))
    predicted_hours = (g3_step_seconds + start_extra + save_extra) / 3600
    models.append({
        'model': name, 'coefficients_seconds': beta.tolist(),
        'validation': validations,
        'g3_one_epoch_training_hours': predicted_hours,
        'g3_two_epoch_training_hours': (g3_step_seconds * 2 + start_extra + save_extra) / 3600,
        'remaining_of_12h_before_setup_eval': 12-predicted_hours,
    })
chosen = min(models, key=lambda m: max(abs(v['held_back_total_relative_error']) for v in m['validation']))
observed_hours = train['seconds'] / 3600
length_min = min(r['tokens'] for r in g1)
length_max = max(r['tokens'] for r in g1)
projection = {
    'time': datetime.datetime.now().astimezone().isoformat(),
    'input_pins': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths.values()},
    'measured_g1_training_hours': observed_hours,
    'g1_seconds_quantiles': {str(q): float(np.quantile(y, q)) for q in [0, .5, .9, .99, 1]},
    'g1_training_tokens': sum(r['tokens'] for r in g1),
    'g3_training_tokens': sum(r['tokens'] for r in g3),
    'g3_sources_outside_observed_length_range': sum(not length_min <= r['tokens'] <= length_max for r in g3),
    'linear_token_scaling_hours': observed_hours * sum(r['tokens'] for r in g3) / sum(r['tokens'] for r in g1),
    'models': models,
    'selected_by_heldback_total_error': chosen['model'],
    'selected_training_hours': chosen['g3_one_epoch_training_hours'],
    'limitations': [
        'Single collected T4 run; timing validation is not model-quality validation.',
        'Excludes bootstrap, input staging, evaluation and variable Kaggle service overhead.',
        'Different length distribution, kernels and LR may change realized timing.',
        'No full-data gate result or G3 launch authorization is inferred.',
    ],
    'decision': 'Use measured G1 length-aware forecast for scheduling. Two complete G3 epochs do not fit12h; reserve evaluation independently and keep G1 quality prerequisite. Do not freeze or launch G3 from this forecast.',
    'gpu_hours_used': 0,
}
out = Path(__file__).parent/'observed-projection.json'
assert not out.exists()
out.write_text(json.dumps(projection, indent=2)+'\n')
print(json.dumps({k: projection[k] for k in ['measured_g1_training_hours','linear_token_scaling_hours','selected_training_hours','selected_by_heldback_total_error','g3_sources_outside_observed_length_range']}))
print(json.dumps(models))
