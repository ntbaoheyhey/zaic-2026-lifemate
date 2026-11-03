"""Run a frozen CLI with portable metadata; never alter model inputs or outputs."""

import copy
import os
from pathlib import Path


def portable_metadata(metadata, repository, data_root):
    result = copy.deepcopy(metadata)
    config = result["config"]
    for key in ("root", "model", "asr_model", "fewshot_bank", "output", "manifest"):
        value = config.get(key)
        if not value or not Path(value).is_absolute():
            continue
        path = Path(value).resolve()
        if key == "root" and path == data_root.resolve():
            config[key] = "$LIFEMATE_DATA_ROOT"
        elif path.is_relative_to(repository.resolve()):
            config[key] = str(path.relative_to(repository.resolve()))
        else:
            raise ValueError("Run metadata contains a nonportable path")
    return result


def main():
    from lifemate import cli, run_io

    original = run_io.RunStore

    class PortableRunStore(original):
        def __init__(self, output, expected, selected_ids, resume=False):
            super().__init__(
                output,
                portable_metadata(
                    expected, Path.cwd(), Path(os.environ["LIFEMATE_DATA_ROOT"])
                ),
                selected_ids,
                resume=resume,
            )

    run_io.RunStore = PortableRunStore
    cli.main()


if __name__ == "__main__":
    main()
