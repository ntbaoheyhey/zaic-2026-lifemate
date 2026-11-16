"""Record the user's explicitly associated CN-3 score without repeating inference."""

import copy
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from autopilot_state import locked
from lifemate.run_io import atomic_json

bus = Path('outputs/handoff/v22')
now = datetime.now().astimezone().isoformat()
prediction = Path('outputs/public/v24-f5-c00004554-final-alpha1-wpl-e4-742ac441-public.jsonl')
validation = json.loads(prediction.with_suffix('.validation.json').read_text())
assert hashlib.sha256(prediction.read_bytes()).hexdigest() == validation['sha256']
assert validation['samples'] == 634 and validation['kit_validation_exit'] == 0
results_path = bus / 'RESULTS.jsonl'
with locked(results_path):
    rows = [json.loads(line) for line in results_path.read_text().splitlines() if line.strip()]
    measured = next(row for row in reversed(rows) if row.get('file') == str(prediction) and row.get('metric') == 'public_file_validated')
    score = copy.deepcopy(measured)
    score.update(time=now, metric='public', value=54.26, public_score=54.26,
                 source='user_report', alpha=1.0, baseline_public=52.35,
                 previous_best=54.46, gain_over_previous_best=-0.20,
                 gain_over_same_line_baseline=1.91, used_for_per_sample_tuning=False,
                 policy='v25.1 with v25.2 CN-4 rule',
                 association_basis='User explicitly replied 54.26000 to the CN-3 F5-final score request.')
    prior = [row for row in rows if row.get('metric') == 'public' and row.get('file') == str(prediction)]
    if prior:
        assert prior[-1]['public_score'] == 54.26
        score = prior[-1]
    else:
        with results_path.open('a') as handle:
            handle.write(json.dumps(score) + '\n')
    atomic_json(prediction.with_suffix('.score.json'), score)

effects_path = bus / 'v251A-Sunday-effects.json'
with locked(effects_path):
    effects = json.loads(effects_path.read_text())
    effects['scores']['F5'] = 54.26
    effects.update(time=now, scored_finals=3, finals_above_52_35=3,
                   more_training_F5_vs_52_35=1.91, F4_vs_F5_no_SYNTH=0.20,
                   SYNTH_conclusion='Unresolved: the only complete SYNTH pair is F4, at -0.47; the two-line main effect requires F5syn.',
                   recipe_conclusion='F4-final54.46 versus F5-final54.26 differs by0.20, inside the1.0 selection tie band; no reliable recipe winner.',
                   training_conclusion='F5-final54.26 exceeds the same-line, same-ASR baseline52.35 by1.91. Supports continuation as an operational choice; no private-test guarantee.',
                   CN4='F5syn-final: F5-final54.26 meets the v25.2 threshold53.46. Await a validated file by10:30.',
                   W2b='Highest-scored F4-line candidate remains TOP. Prepare one SYNTH arm, one no-SYNTH arm and seed2 for a soup; revise SYNTH use only after the complete pair evidence.',
                   final_selection=False)
    atomic_json(effects_path, effects)

for filename, effect_key in [('A2B.json', 'v251_public_effects'), ('A2D.json', 'public_effects_v251')]:
    path = bus / filename
    with locked(path):
        data = json.loads(path.read_text())
        data[effect_key] = effects
        data['updated_at'] = now
        if filename == 'A2B.json':
            assert data['best_llm_now']['public_score'] == 54.46
            data['portal_budget_v251'].update(time=now, Sunday_scored=3, Sunday_remaining=2,
                                              Monday_remaining=5, total_remaining=7,
                                              basis='Three user-reported Sunday scores; assumes no additional unreported uploads.')
        else:
            assert data['top_llm']['public_score'] == 54.46
            if not any(row.get('score_receipt') == str(prediction.with_suffix('.score.json')) for row in data['slot_decisions']):
                data['slot_decisions'].append({
                    'time': now, 'policy': 'v25.2', 'slot': 'CN-4',
                    'status': 'F5SYN_RETAINED_PENDING_VALIDATED_FILE',
                    'decision': 'F5-final54.26 >=53.46: keep F5syn-final in CN-4. F4 remains numeric TOP54.46; CN-5 remains the passing F4-c child. Uniform F4/F4syn soup is being prepared for the winning-line soup slot.',
                    'score_receipt': str(prediction.with_suffix('.score.json')),
                })
        atomic_json(path, data)

upload_path = bus / 'v251A-Sunday-upload-list.json'
with locked(upload_path):
    data = json.loads(upload_path.read_text())
    for slot in data['slots']:
        if slot['slot'] == 'CN-3':
            slot.update(status='SCORED', public_score=54.26, scored_at=now)
        elif slot['slot'] == 'CN-4':
            slot['selection_reason'] = effects['CN4']
    data.update(Sunday_used=3, Sunday_remaining=2, updated_at=now,
                policy='v25.1 with v25.2 CN-4 rule')
    atomic_json(upload_path, data)

public_path = bus / 'PUBLIC.md'
with locked(public_path):
    text = public_path.read_text()
    text = text.replace('CN-3 F5 is now verified ready; CN-4 F5syn remains pending.',
                        'CN-3 F5 is now scored54.26; CN-4 F5syn remains pending and retains its slot because54.26>=53.46.')
    text = text.replace('public.jsonl — READY;32 empty;92 asks;1 timeout@50;21 T4 samples>30s;',
                        'public.jsonl — SCORED 54.26;32 empty;92 asks;1 timeout@50;21 T4 samples>30s;')
    text = text.replace('| dbbfbd0cc7dccad53d77493bcfa7e6a3617cf05a7f34cdbfe03955bea4d38e15 | awaiting user score |',
                        '| dbbfbd0cc7dccad53d77493bcfa7e6a3617cf05a7f34cdbfe03955bea4d38e15 | 54.26 (user reported) |')
    old = 'Two scores are now available: F4-final54.46 and F4syn-final53.99.'
    text = text.replace(old, 'Three scores are available: F4-final54.46, F4syn-final53.99 and F5-final54.26. The current three-score interpretation below supersedes the earlier two-score interpretation.')
    heading = '## Sunday CN-3 F5-final scored54.26'
    if heading not in text:
        text += '\n\n' + heading + ' — ' + now + '\n\n'
        text += ('User explicitly associated54.26000 with CN-3 F5-final. The local634-row file hash matches its retained official-kit validation; portal bytes were not independently observed. '
                 'F5 continuation improves over F5-c1646 with the same frozen ASR by1.91 points (52.35 to54.26). All three scored finals exceed52.35. '
                 'F4-final remains numeric BEST54.46, only0.20 above F5-final; the recipe comparison is unresolved. '
                 'The only complete SYNTH pair remains F4syn-F4=-0.47; neither the overall SYNTH effect nor the two-line main effect is estimable without F5syn. '
                 'Under v25.2,54.26>=53.46 retains F5syn-final in CN-4; CN-5 remains F4-c after passing-pilot verification and terminal collection. '
                 'Sunday has two uploads left, assuming no unreported uploads. The1.0 tie band contains all three files; no final Docker choice or private-test gain is established. '
                 'Evidence: outputs/handoff/v22/v251A-Sunday-effects.json.\n')
    public_path.write_text(text)

duplicates_path = bus / 'v251A-duplicates.json'
with locked(duplicates_path):
    data = json.loads(duplicates_path.read_text())
    receipt = Path('outputs/kaggle/v251a-f5-final-dup-01/collected/collection.json')
    if receipt.exists():
        record = json.loads(receipt.read_text())
        assert record['remote_status'] in ('CANCELLED', 'CANCEL_ACKNOWLEDGED')
        data['public'].update(status='ORIGINAL_VALIDATED_LOSER_CANCELLED_COLLECTED',
                              loser_collection_receipt=str(receipt), updated_at=now)
        atomic_json(duplicates_path, data)

print(json.dumps({'recorded': 54.26, 'F5_gain': 1.91, 'numeric_best': 54.46,
                  'F4_F5_gap': 0.20, 'CN4': 'F5syn-final', 'Sunday_remaining': 2}))
