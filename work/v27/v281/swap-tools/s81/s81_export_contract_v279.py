"""Bind the selected soup to its exact scored public and actual export."""
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT / p) for p in ('work/v27/v281', 'work/v27', '.worktrees/ship/scripts', '.worktrees/ship/src')]
from common import HERE, load
from dossier_contract import export
from swap_policy import require_intake
JOB = 'v27b-s81-merge-01'
BASE = ROOT / 'outputs/release/v28-s81'
BUS = ROOT / 'outputs/handoff/v22'
REMOTE = HERE / 'exports' / JOB
LOCAL = BASE / 'local-export-v279'
ASR = ROOT / 'outputs/release/v26-s2-pre/context-v279/package/models/asr'
def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
def evidence():
    chosen = require_intake('s81')
    remote, plan, source, payload, release, pins = export('s81')
    assert pins['release_sha256'] == chosen['export_release_sha256']
    delivery = load(BUS / 'C/v27C-v27b-s81-public-01-delivery-v281.json')
    assert delivery['sha256'] == chosen['selected']['sha256']
    return release, load(remote / 'collected/terminal.json'), {**pins, 'public_sha256': delivery['sha256']}
