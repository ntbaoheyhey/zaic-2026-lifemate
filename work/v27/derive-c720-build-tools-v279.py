"""Derive candidate-only seal, image and output-contract tools from checked S2."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
work = root / 'work/v27'
sources, outputs = {}, {}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def replace(raw, before, after):
    assert raw.count(before) == 1, before
    return raw.replace(before, after)

def convert(name, target):
    path = work / name
    sources[name] = sha(path)
    raw = path.read_text().replace('v26-s2-pre', 'v27-g1d-c720').replace('S2', 'c720')
    raw = raw.replace('qualification-preparation-v278', 'qualification-v279')
    raw = raw.replace('parity-evidence-v278', 'parity-evidence-v279').replace('full-parity-v278', 'full-parity-v279')
    raw = raw.replace("'date_table': False", "'date_table': True")
    raw = raw.replace("and not flags['date_table']", "and flags['date_table']")
    return raw

def save(name, raw):
    with (work / name).open('x') as handle:
        handle.write(raw)
    outputs[name] = sha(work / name)

raw = convert('seal-s2-v279.py', 'seal-c720-v279.py')
raw = replace(raw, "required = [checker, producer]\ncontext_review_path = bus / 'C/v27C-c720-context-v279.json'\ncontext_review = load(context_review_path)\nassert context_review['verdict'] == 'GO' and context_review['separate_checker']", "context_review_path = bus / 'C/v27C-c720-context-v279.json'\nrequired = [checker, producer]\nmissing_context = not context_review_path.exists()")
raw = replace(raw, "missing = [str(p.relative_to(root)) for p in required if not p.exists()]", "missing = [str(p.relative_to(root)) for p in [*required, context_review_path] if not p.exists()]")
raw = replace(raw, "assert datetime.now().astimezone().isoformat()", "context_review = load(context_review_path)\nassert context_review['verdict'] == 'GO' and context_review['separate_checker']\nassert datetime.now().astimezone().isoformat()")
save('seal-c720-v279.py', raw)
save('checker/c720-seal-v279.py', convert('checker/s2-seal-v279.py', 'checker/c720-seal-v279.py'))

raw = convert('build-s2-final-v279.py', 'build-c720-v279.py')
raw = replace(raw, 'import hashlib\n', 'import argparse\nimport hashlib\nimport os\n')
raw = replace(raw, "review = load(root / 'outputs/handoff/v22/C/v27C-c720-seal-v279.json')", "parser = argparse.ArgumentParser(description=__doc__)\nparser.add_argument('--execute', action='store_true')\nargs = parser.parse_args()\nreview_path = root / 'outputs/handoff/v22/C/v27C-c720-seal-v279.json'\nif not review_path.exists():\n    print(json.dumps({'status': 'BLOCKED_C720_SEAL', 'mutated': False}))\n    raise SystemExit(2 if args.execute else 0)\nreview = load(review_path)")
start = raw.index("s3_review = load(root / 'outputs/handoff/v22/C/v27C-S3-seal-v278.json')")
end = raw.index("assert not (root / 'outputs/handoff/mac-model.lockdir').exists()", start)
raw = raw[:start] + raw[end:]
raw = replace(raw, "assert not subprocess.check_output(['docker', 'ps', '-q']).strip(), 'Require idle Docker VM'", "if not args.execute:\n    print(json.dumps({'status': 'READY_C720_BUILD', 'mutated': False}))\n    raise SystemExit\nassert not subprocess.check_output(['docker', 'ps', '-q']).strip(), 'Require idle Docker VM'")
raw = replace(raw, "tag = 'lifemate:v27-s2pre-vk2-final'", "tag = 'lifemate:v27-g1d-c720-vk2-final'")
raw = replace(raw, "target.mkdir()", "lock = root / 'outputs/handoff/mac-model.lockdir'\nlock.mkdir()\n(lock / 'owner.json').write_text(json.dumps({'pid': os.getpid(), 'operation': 'c720-image-build', 'time': datetime.now().astimezone().isoformat()}) + '\\n')\ntarget.mkdir()")
raw += "\n# On failure keep the build lock/evidence for explicit diagnosis, never auto-replay.\n(lock / 'owner.json').unlink()\nlock.rmdir()\n"
save('build-c720-v279.py', raw)
save('run-k5-c720-v279.py', convert('run-k5-s2-final-v279.py', 'run-k5-c720-v279.py'))
save('checker/c720-static-v279.py', convert('checker/s2-static-v279.py', 'checker/c720-static-v279.py'))
with (work / 'c720-build-tools-v279.json').open('x') as handle:
    json.dump({'sources_sha256': sources, 'outputs_sha256': outputs, 'executed': False}, handle, indent=2)
print(json.dumps({'outputs_sha256': outputs, 'executed': False}))
