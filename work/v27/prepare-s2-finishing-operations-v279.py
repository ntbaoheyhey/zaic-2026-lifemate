"""Prepare S2-specific seal/build/K5 operations; never seal or build here."""
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
work = repo / 'work/v27'
pending = {}
def derive(source, target, changes):
    value = (work / source).read_text()
    for old, new in changes:
        assert old in value, (source, old)
        value = value.replace(old, new)
    assert not (work / target).exists()
    compile(value, target, 'exec')
    pending[target] = value

common = [('outputs/release/v27-s3', 'outputs/release/v26-s2-pre'),
          ('context-v278', 'context-v279'), ('seal-v278', 'seal-v279')]
derive('seal-s3-v279m.py', 'seal-s2-v279.py', common + [
    ('checked S3 context', 'checked S2 context'),
    ('v27C-S3-full-parity-v278.json', 'v27C-S2-full-parity-v278.json'),
    ("required = [checker, producer]", "required = [checker, producer]\ncontext_review_path = bus / 'C/v27C-S2-context-v279.json'\ncontext_review = load(context_review_path)\nassert context_review['verdict'] == 'GO' and context_review['separate_checker']"),
    ("assert release['status'] == 'qualification'", "assert release['status'] == 'qualification'\nassert sha(context / 'release.json') == context_review['release_sha256']\nassert sha(source / 'release.json') == context_review['qualified_release_sha256']"),
    ("for name in ('v27C-VK2-source.json', 'v27C-G1d-dossier.json', 'v27C-controller-freeze.json', 'v27C-S3-preseal-output-contract.json'):",
     "for name in ('v27C-VK2-source.json', 'v27C-controller-freeze.json', 'v27C-S2-context-v279.json'):"),
    ("assert load(context / 'config/controller.json')['max_recovery_calls'] == 3",
     "config = load(context / 'config/controller.json')\nassert config['max_recovery_calls'] == 3\nassert config['flags'] == {'recover_empty_search': True, 'date_table': False, 'untranslated_fallback': False}"),
    ("              parity_checker_sha256=sha(checker),", "              parity_checker_sha256=sha(checker),\n              context_checker_sha256=sha(context_review_path),"),
])
derive('checker/s3-seal-v278.py', 'checker/s2-seal-v279.py', common + [
    ('v27C-S3-full-parity-v278.json', 'v27C-S2-full-parity-v278.json'),
    ('v27C-S3-seal-v279.json', 'v27C-S2-seal-v279.json'),
    ('Sealed S3 context', 'Sealed S2 context'),
    ("release = load(context / 'release.json')", "release = load(context / 'release.json')\ncontext_review_path = root / 'outputs/handoff/v22/C/v27C-S2-context-v279.json'\ncontext_review = load(context_review_path)\nassert context_review['verdict'] == 'GO' and context_review['separate_checker']\nassert sha(out / 'seal-v279/materialized-release-before-seal.json') == context_review['release_sha256']\nassert sha(source / 'release.json') == context_review['qualified_release_sha256']"),
    ("assert release == expected", "assert release == expected\nconfig = load(context / 'config/controller.json')\nassert config['max_recovery_calls'] == 3\nassert config['flags'] == {'recover_empty_search': True, 'date_table': False, 'untranslated_fallback': False}"),
])
derive('build-s3-final-v279m.py', 'build-s2-final-v279.py', common + [
    ('sealed S3', 'sealed S2'), ('final-build-v278', 'final-build-v279'),
    ('v27C-S3-seal-v279.json', 'v27C-S2-seal-v279.json'),
    ("assert shutil.disk_usage(root).free / 2**30 >= 95", "assert shutil.disk_usage(root).free / 2**30 >= 95\ns3_review = load(root / 'outputs/handoff/v22/C/v27C-S3-seal-v278.json')\ns3_built = load(root / 'outputs/release/v27-s3/final-build-v278/image.json')\nassert s3_review['verdict'] == 'GO' and s3_built['sealed']\nassert s3_built['release_sha256'] == s3_review['release_sha256']\nassert not (root / 'outputs/handoff/mac-model.lockdir').exists()\nassert not subprocess.check_output(['docker', 'ps', '-q']).strip(), 'Require idle Docker VM'"),
    ('lifemate:v27-s3-vk2-final', 'lifemate:v27-s2pre-vk2-final'),
    ('BUILDING_SEALED_S3', 'BUILDING_SEALED_S2'),
])
derive('run-k5-final-v278.py', 'run-k5-s2-final-v279.py', common[:2] + [
    ('sealed S3', 'sealed S2'), ('final-build-v278', 'final-build-v279'),
    ('v27C-S3-final-output-contract-v278.json', 'v27C-S2-final-output-contract-v279.json'),
    ("'VK2_ready_after_both_steps': args.checker", "'VK2_ready_after_both_steps': False"),
])
for target, value in pending.items():
    with (work / target).open('x') as stream:
        stream.write(value)
print('Four S2 finishing operations compiled; successful paths remain unexecuted.')
