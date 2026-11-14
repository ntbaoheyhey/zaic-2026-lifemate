#!/usr/bin/env bash
set -euo pipefail
rehearsal_python="${C_REHEARSAL_PYTHON:-$(python3 -c 'from pathlib import Path; print(Path("outputs").resolve().parent / "work/v20/asr-venv/bin/python")')}"
exec nice -n 10 "$rehearsal_python" work/c-rehearsal/run.py "$@"
