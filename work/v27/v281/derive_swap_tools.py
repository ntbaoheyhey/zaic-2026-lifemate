"""Prepare isolated host route copies, retaining unchanged inference/runtime code."""
import ast
import hashlib
import json
from common import ROOT, HERE, job, load, sha, write, now

FILES = [
    'download-c720-v279.py', 'materialize-c720-v279.py',
    'checker/c720-local-weights-v279.py', 'checker/c720-context-v279.py',
    'seal-c720-v28.py', 'checker/c720-seal-v28.py', 'build-c720-v279.py',
    'run-k5-c720-v279.py', 'checker/c720-static-v279.py',
    'c720-smoke-driver-v279.py', 'c720-vm-v279.py', 'c720-cpu3-v279.py', 'checker/c720-cpu3-v279.py',
    'export-c720-v279.py', 'checker/c720-tar-scan-v279.py',
    'extract-c720-archive-config-v279.py', 'checker/c720-k3-import-v279.py', 'checker/c720-content-v279.py']


def transform(key, filename, original):
    checker = filename.startswith('checker/')
    script_root = 'work/v27/v281/swap-tools/' + key
    text = original.replace('v27-g1d-c720', 'v28-' + key)
    text = text.replace('zac2026_lifemate_v27_c720', 'zac2026_lifemate_v28_' + key)
    text = text.replace('c720', key).replace('C720', key.upper())
    # Preserve shared dependencies; the copies have three additional path levels.
    text = text.replace('Path(__file__).resolve().parents[3]', 'Path(__file__).resolve().parents[6]') if checker else text.replace('Path(__file__).resolve().parents[2]', 'Path(__file__).resolve().parents[5]')
    parent = '6' if checker else '5'
    prefix = "import sys as _route_sys\nfrom pathlib import Path as _RoutePath\n_route_root = _RoutePath(__file__).resolve().parents[" + parent + "]\n_route_sys.path[:0] = [str(_route_root / p) for p in ('" + script_root + "', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]\n"
    tree = ast.parse(text)
    first = tree.body[0]
    offset = first.end_lineno if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str) else 0
    lines = text.splitlines(keepends=True)
    lines.insert(offset, prefix)
    text = ''.join(lines)
    if filename == 'download-c720-v279.py':
        account = load(HERE / 'exports' / job(key, 'merge') / 'collected/terminal.json')['account']
        text = text.replace("'acc4'", repr(account)).replace("['lanes']['A']", "['lanes']['M']")
    if filename in ('materialize-c720-v279.py', 'checker/c720-context-v279.py'):
        variable = 'root' if checker else 'ROOT'
        text = text.replace("BASE / 'qualification-v279/source'", variable + " / 'work/v27/v281/qualification/" + key + "/source'")
        text = text.replace("BASE / 'dossier-checked-v279'", variable + " / 'work/v27/v281/dossiers/" + key + "/checked'")
        text = text.replace('v27C-' + key + '-dossier-v279.json', 'v27C-' + key + '-dossier-v281.json')
    if filename == 'materialize-c720-v279.py':
        old = "required = [BUS / f'C/v27C-" + key + "-{kind}-v279.json' for kind in ('local-weights', 'dossier', 'parity-plans')]"
        new = "required = [BUS / 'C/v27C-" + key + "-local-weights-v279.json', BUS / 'C/v27C-" + key + "-dossier-v281.json', BUS / 'C/v27C-" + key + "-parity-source-v281.json']"
        assert old in text
        text = text.replace(old, new)
    if filename in ('seal-c720-v28.py', 'checker/c720-seal-v28.py'):
        text = text.replace("out / 'qualification-v279/source'", "root / 'work/v27/v281/qualification/" + key + "/source'")
        text = text.replace('v27C-' + key + '-full-parity-v28.json', 'v27C-' + key + '-full-parity-v281.json')
        text = text.replace("out / 'parity-evidence-v28/summary.json'", "root / 'work/v27/v281/qualification/" + key + "/parity-producer/summary.json'")
    if filename == 'c720-smoke-driver-v279.py':
        text = text.replace('work/v27/' + key + '-', script_root + '/' + key + '-')
    if filename == 'build-c720-v279.py':
        old = "assert not subprocess.check_output(['docker', 'ps', '-q']).strip(), 'Require idle Docker VM'"
        assert old in text
        text = text.replace(old, "from swap_policy import require_final_choice\nrequire_final_choice('" + key + "')\n" + old)
    assert 'timing_authority(' not in text
    assert 'outputs/release/v27-g1d-c720' not in text and 'v27C-c720-' not in text
    ast.parse(text)
    return text


def contract(key):
    return '''"""Bind the selected soup to its exact scored public and actual export."""
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT / p) for p in ('work/v27/v281', 'work/v27', '.worktrees/ship/scripts', '.worktrees/ship/src')]
from common import HERE, load
from dossier_contract import export
from swap_policy import require_intake
JOB = 'v27b-KEY-merge-01'
BASE = ROOT / 'outputs/release/v28-KEY'
BUS = ROOT / 'outputs/handoff/v22'
REMOTE = HERE / 'exports' / JOB
LOCAL = BASE / 'local-export-v279'
ASR = ROOT / 'outputs/release/v26-s2-pre/context-v279/package/models/asr'
def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
def evidence():
    chosen = require_intake('KEY')
    remote, plan, source, payload, release, pins = export('KEY')
    assert pins['release_sha256'] == chosen['export_release_sha256']
    delivery = load(BUS / 'C/v27C-v27b-KEY-public-01-delivery-v281.json')
    assert delivery['sha256'] == chosen['selected']['sha256']
    return release, load(remote / 'collected/terminal.json'), {**pins, 'public_sha256': delivery['sha256']}
'''.replace('KEY', key)


def prepare(key):
    assert key in ('s81', 's82', 's83')
    out = HERE / 'swap-tools' / key
    assert not out.exists()
    rows = []
    for filename in FILES:
        source = ROOT / 'work/v27' / filename
        newname = filename.replace('c720', key)
        target = out / newname
        content = transform(key, filename, source.read_text())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        rows.append({'original': str(source.relative_to(ROOT)), 'original_sha256': sha(source),
                     'path': newname, 'sha256': sha(target)})
    target = out / (key + '_export_contract_v279.py')
    target.write_text(contract(key)); ast.parse(target.read_text())
    write(out / 'derivation.json', {'time': now().isoformat(), 'candidate': key, 'files': rows,
          'contract_sha256': sha(target), 'generator_sha256': sha(__file__), 'executed': False,
          'scope': 'Conditional host preparation only; no download, context, seal, image or archive'})
    print(json.dumps({'candidate': key, 'host_scripts': len(rows) + 1, 'executed': False}))


if __name__ == '__main__':
    import sys
    prepare(sys.argv[1])
