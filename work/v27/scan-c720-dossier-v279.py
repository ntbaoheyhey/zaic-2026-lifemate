"""Run the unchanged quarantine scanner on the completed c720 source dossier."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
script = Path.home() / '.codex/worktrees/c-asr/zaic/work/c-analysis/v26_f4_source_audit.py'
assert script.is_file()
subprocess.run([sys.executable, str(script), '--root', str(root),
    '--dossier', str(root / 'outputs/release/v27-g1d-c720/dossier-complete-v279-r02'),
    '--data-root', str(Path.home() / 'Downloads/train+public_test'),
    '--output', str(root / 'outputs/handoff/v22/C/analysis-public/v27-c720-dossier-source-scan-r01.json')],
    check=True)
