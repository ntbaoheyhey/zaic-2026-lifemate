# LifeMate teammate synthesis pack v1

Input policy: catalog/code and program-invented fixtures only; no test examples.
The only real examples included are 30 official TRAIN samples (old apps).
Python 3.10+; verified using Python 3.11 in an isolated temporary venv outside the repo.
Standard library only. No audio, weights, credentials, test state or data directory.
The archive extracts directly into your chosen folder (normally ~/lifemate-synth/).

## Files
- tools/all_tools.json: full union, 181 tools across 57 apps (including sys).
- tools/new_apps_tools.json: exactly 34 tools for the 11 new apps.
- kit/zaic_tools/: official train runtime plus 11 new app modules and _geo/_shop_match.
- kit/zaic_tools/validate.py and kit/zaic_tools/utils.py: schema checks and canon/hash.
- tools/source-provenance.json: hashes and executable-code identity for every kit module.
- tools/kit-diff.json: source diff and copy policy; tools/build-receipt.json: selection counts.
- fixtures/builders.py: importable original U2 invented builders, plus __init__.py.
- fixtures/examples/<app>.json: one invented state per new app.
- fixtures/demo_<app>.py: actual read/write replay and hash, one per new app.
- public_transit uses filenames examples/transit.json and demo_transit.py.
- translator has no write tool: its demo pairs translate with the old notes.create.
- examples/train-30.jsonl: 30 real train samples, full unchanged current environment.
- examples/synth-format-5.jsonl: five retained U2 rows in lane A's trainer format.
- examples/teammate-format-5.jsonl: the same five rows in teammate format.
- FORMAT.md: exact fields, history boundary, conversion, noise and minimality contracts.
- synthlib.py: portable replay/render API; validate_synth.py: validator and self-test.
- tools/convert_to_trainer.py: intake converter (lane C runs it).
- tools/trainer-system.txt: existing trainer prompt; train-sentence-hashes.json: train dedup.
- conventions.md: descriptive statistics computed only from train labels.
- asr_confusions.json and apply_confusions.py: real train-only W-PM crossfit errors/noise.
- requirements.txt: intentionally empty; FILES.txt: every exact relative file name.
- tools/leak-check.json and tools/verification.json: export checks and clean-env receipt.

## Runtime details
The two kit copies were diffed before copying. Train code is retained; only the eleven
new app modules and their two shared helpers are added. Automatic discovery registers
them. Their source code is API specification, never evaluation examples.
Train utils.canon is retained intact: its LIVE_APPS/FREE_TEXT_KEYS differ from the
other kit copy. Always compute hashes with this included runtime for synthesis.
Minimality also compares full raw state; hash equality alone is insufficient.
Only trivial docstring demo split/IDs were renamed; executable kit code is unchanged.

## Commands (run from the extracted pack root)
```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-index -r requirements.txt
.venv/bin/python validate_synth.py --selftest
.venv/bin/python fixtures/demo_grocery.py
.venv/bin/python validate_synth.py examples/teammate-format-5.jsonl --output accepted.jsonl --report validation-report.json --jobs 4
.venv/bin/python tools/convert_to_trainer.py accepted.jsonl --output trainer.jsonl --noisy
.venv/bin/python validate_synth.py trainer.jsonl --format trainer --output accepted-trainer.jsonl --report trainer-report.json --jobs 4
.venv/bin/python apply_confusions.py 'Mua hai hộp sữa rồi ghi chú giúp tôi.' --seed 2026
```
Every demo_<app>.py was also run in the clean venv. New batches use the same validator.
An in-memory environment needs no dataset folder:
```python
from synthlib import make_env, load_rows

row = load_rows("examples/teammate-format-5.jsonl")[0]
env = make_env(row)  # exact Session class returned by official ToolEnv
for turn in row["history"]:
    for call in turn.get("tool_calls", []):
        print(env.call(call["name"], call["arguments"]))
for call in row["label"]["tool_calls"]:
    print(env.call(call["name"], call["arguments"]))
print(env.get_state_hash())  # official SHA-256 over utils.canon of state
```
ToolEnv itself is file-backed; use the equivalent Session above for invented fixtures.
ASR target CER defaults to seeded 5–12%; achieved CER is reported and may differ on
short sentences or unavailable patterns. No unsupported random errors are fabricated.
Validator PASS still needs the lane C intake audit for request-to-action correctness.

Leak check: path violations=0; non-code evaluation-ID occurrences=0;
exclusive eight-word transcript n-gram overlaps=0 (train overlaps excluded).
All public transcript comparisons stay local; no detector corpus is included.
