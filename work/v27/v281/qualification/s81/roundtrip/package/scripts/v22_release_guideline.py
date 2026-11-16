"""Generate the shell, notebook and documentation required by the official guide."""

import json
from pathlib import Path

TOOLING = {"jupyterlab": "4.4.10", "ipykernel": "6.30.1"}


def notebook():
    cells = [
        """# 1. Fix every random seed before starting the model process.
import os
import sys
from pathlib import Path

RELEASE = Path('/code').resolve()
sys.path[:0] = [str(RELEASE / 'package/scripts'), str(RELEASE / 'package/src')]
from v22_release_model import seed_everything
seed_everything(2026)
""",
        """# 2. Load all models/resources outside the per-sample clock.
from v22_release_entrypoint import prepare_session
from v24_release_qualification import notebook_options

session = prepare_session(
    RELEASE, Path(os.environ.get('LIFEMATE_DATA_ROOT', '/data')),
    Path('/result/jupyter_submission.jsonl'),
    **notebook_options(),
)
session.load()
""",
        """# 3. Read the selected test split; audio is read inside the sample clock.
test_cases = session.read_samples()
print({'samples': len(test_cases)})
""",
        """# 4. Run the same agent, ToolEnv, 30-second watchdog and durable writer as CLI.
# Each output contains id, tool_calls, state_hash and measured integer time in ms.
result = session.predict(include_time=True)
print(result)
""",
    ]
    for index, code in enumerate(cells):
        compile(code, f"official-notebook-cell-{index + 1}", "exec")
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "cells": [
            {
                "id": f"step-{index + 1}",
                "cell_type": "code",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": code.splitlines(keepends=True),
            }
            for index, code in enumerate(cells)
        ],
    }


def write_files(output):
    output = Path(output)
    files = {
        "predict.sh": r"""#!/bin/bash
set -u
mkdir -p /result
python /code/package/scripts/v22_release_entrypoint.py "$@" 2>&1 | tee -a /result/predict.log
status=${PIPESTATUS[0]}
echo "{\"entrypoint_exit\": $status}" | tee -a /result/predict.log
if [ "$#" -eq 0 ]; then
  python /code/package/scripts/ensure_submission.py --data "${LIFEMATE_DATA_ROOT:-/data}" --output /result/submission.jsonl 2>&1 | tee -a /result/predict.log
  exit ${PIPESTATUS[0]}
fi
exit $status
""",
        "start_jupyter.sh": """#!/bin/sh
set -eu
cd /code
LIFEMATE_JUPYTER_PASSWORD_HASH="$(python -c 'from jupyter_server.auth import passwd; print(passwd("zac2026"))')"
exec jupyter lab --port 9777 --ip 0.0.0.0 --IdentityProvider.token=zac2026 --PasswordIdentityProvider.hashed_password="$LIFEMATE_JUPYTER_PASSWORD_HASH" --allow-root --no-browser --ServerApp.root_dir=/code
""",
        "predict_notebook.ipynb": json.dumps(notebook(), indent=2) + "\n",
        "README.md": """# LifeMate frozen solution

Run `bash /code/predict.sh` with the supplied test folder mounted read-only at
`/data` and a writable `/result`. Output is `/result/submission.jsonl`.
The container needs one NVIDIA GPU and no network access. `--limit N` selects
a prefix for smoke tests. A restart recovers completed rows without replaying tools.

The agent batches the history and final audio clips, uses the merged Qwen3-4B
Instruct-2507 model with the I10 controller and calls the supplied split's ToolEnv.
There is one ToolEnv per sample. The agent receives only its permitted API results.
Context is at most 16,384 tokens. The internal deadline is 27 seconds and an
independent process watchdog stops sample execution at 30 seconds.

`release.json` records the frozen ASR/LLM identities, conservative parameter counts,
licences, release dates, file hashes, dependency versions and controller settings.
Only inference weights are embedded. No external model is used at inference.

For timing, run `bash /code/start_jupyter.sh`, open port 9777 with token or password `zac2026`,
and run all cells of `predict_notebook.ipynb`. Separate cells fix seeds, load models,
read test cases and execute the same agent. The notebook writes
`/result/jupyter_submission.jsonl`, including integer milliseconds in `time`.
Both entrypoints print model-load and per-sample prediction times. They use the
same decoding, timeout and environment policy; the notebook never copies CLI results.

See `training_code/README.md` for reproduction inputs and source code.
""",
        "training_code/README.md": """# Training reproduction

The complete training programs are under `../package/scripts` and the library is
under `../package/src/lifemate`. Inference imports only the supplied split's
`zaic_tools`; it does not bundle an alternate evaluation environment.

The frozen selection's `reproduction.json` records the exact training commands,
seeds, ordered checkpoint chain, pinned original-model revisions and immutable
training-data URLs with hashes. This manifest is added when the final model
selection is sealed; a source-only context is not a submission.

Training reproduction may access the Internet, as permitted by the official guide.
Obtain the pinned data/model sources listed in the manifest and verify each hash
before running its commands. Private Kaggle resources are shared with the Zalo AI
Challenge 2026 group. Access must be verified before handing over the Docker image.
Do not substitute updated datasets or models after the submission deadline.
Base training weights are fetched from their pinned sources and are not embedded
in the inference image. Public/private test data is never a training input.
""",
    }
    for name, text in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if path.suffix == ".sh":
            path.chmod(0o755)
    return sorted(files)
