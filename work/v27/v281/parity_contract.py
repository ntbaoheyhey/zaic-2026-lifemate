"""Small host-only helpers for immutable W4b qualification transports."""
import ast
import base64
import json
import sys
import zlib
from common import ROOT, HERE, load, sha

sys.path.append(str(ROOT / '.worktrees/ship/scripts'))
from v24_release_prepare import notebook
from parity_admission import EXCLUDED, FINISH, PHYSICAL_HOURS, WALL_SECONDS, caps


def registered(key, name):
    rows = [r for r in load(HERE / 'parity-registry.json')['jobs']
            if r['candidate'] == key and r['job'] == name]
    if len(rows) != 1 or key not in ('s81', 's82', 's83'):
        raise ValueError('Require one preregistered, actually launched candidate job')
    return rows[0]


def account_allowed(account):
    if account in EXCLUDED or account not in load(ROOT / 'outputs/handoff/v22/LANES.json')['lanes']['M']['accounts']:
        raise ValueError('Account outside the current owned/eligible set')


def decode(nb):
    if len(nb['cells']) != 1 or nb['cells'][0]['outputs']:
        raise ValueError('Require one unexecuted code cell')
    tree = ast.parse(''.join(nb['cells'][0]['source']))
    assignments = {n.targets[0].id: n.value for n in tree.body
                   if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    encoded = ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
    return json.loads(zlib.decompress(base64.b64decode(encoded, validate=True))), ast.literal_eval(assignments['plan'])


def source_check_path(key):
    return ROOT / 'outputs/handoff/v22/C' / f'v27C-{key}-parity-source-v281.json'


def plan_check_path(name):
    return ROOT / 'outputs/handoff/v22/C' / f'v27C-{name}-plan-v281.json'


def locations(key, name):
    registered(key, name)
    work = HERE / 'qualification' / key
    return work, work / 'jobs' / name


def checked_plan(key, name):
    work, dest = locations(key, name)
    review = load(plan_check_path(name))
    assert review['verdict'] == 'GO' and review['separate_checker']
    for path, field in [('plan.json', 'plan_sha256'), ('notebook.ipynb', 'notebook_sha256'), ('receipt.json', 'receipt_sha256')]:
        assert sha(dest / path) == review[field]
    assert sha(work / 'source/release.json') == review['source_release_sha256']
    assert sha(source_check_path(key)) == review['source_checker_sha256']
    receipt, plan = load(dest / 'receipt.json'), load(dest / 'plan.json')
    assert receipt['job'] == plan['job'] == name
    account_allowed(receipt['account'])
    return work, dest, receipt, plan, review
