"""Run the retained quarantine scanner on one new W4b source dossier."""
import subprocess
import sys
from pathlib import Path
from common import ROOT, HERE

key = sys.argv[1]
assert key in ('s81', 's82', 's83')
scanner = Path.home() / '.codex/worktrees/c-asr/zaic/work/c-analysis/v26_f4_source_audit.py'
target = ROOT / 'outputs/handoff/v22/C/analysis-public' / f'v27-{key}-dossier-source-scan-v281.json'
assert not target.exists()
subprocess.run([sys.executable, str(scanner), '--root', str(ROOT),
                '--dossier', str(HERE / 'dossiers' / key / 'prepared'),
                '--data-root', str(Path.home() / 'Downloads/train+public_test'),
                '--output', str(target)], check=True)
