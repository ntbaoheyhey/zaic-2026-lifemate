"""Copy large local artifacts with APFS clones under the shared disk policy."""

import shutil
import subprocess
import sys
from pathlib import Path

CLONE_THRESHOLD = 500 * 1024 * 1024


def copy_artifact(source, destination):
    """Keep copy2 semantics; fail instead of silently duplicating a large Mac file."""
    source, destination = Path(source), Path(destination)
    if destination.is_dir():
        destination /= source.name
    if sys.platform == "darwin" and source.stat().st_size > CLONE_THRESHOLD:
        subprocess.run(
            ["cp", "-c", "-p", str(source.resolve()), str(destination.resolve())],
            check=True,
        )
        return str(destination)
    return shutil.copy2(source, destination)
