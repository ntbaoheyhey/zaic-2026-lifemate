"""Exercise the notebook's exact CPU setup against four Kaggle mount layouts."""

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import patch

from kaggle_inputs import sha256_file


def setup_cell(kind, job_id, extra):
    """Embed the shared CPU validator, not a separately maintained simulation."""
    runtime = Path(__file__).with_name("kaggle_inputs.py").read_text()
    source = (
        runtime
        + f"""
WORK = Path.cwd()
INPUT = WORK.parent / "input"
TEMP = WORK.parent / "temp" / {job_id!r}
prepared = prepare_input(INPUT, TEMP, {kind!r})
BUNDLE = prepared["bundle"]
config = prepared["config"]
"""
        + extra
    )
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["lifemate-preflight"]},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


def preflight(notebook, dataset, external_inputs=(), *, extra_datasets=()):
    notebook, dataset = Path(notebook), Path(dataset)
    metadata_path = notebook.parent / "kernel-metadata.json"
    if metadata_path.is_file():
        metadata = json.loads(metadata_path.read_text())
        title_slug = re.sub(r"[^a-z0-9]+", "-", metadata["title"].lower()).strip("-")
        if metadata["id"].rsplit("/", 1)[-1] != title_slug:
            raise ValueError("Notebook title resolves to a different Kaggle slug")
    document = json.loads(notebook.read_text())
    cells = [c for c in document["cells"] if c["cell_type"] == "code"]
    for cell in cells:
        compile("".join(cell["source"]), "notebook", "exec")
    if not cells or "lifemate-preflight" not in cells[0]["metadata"].get("tags", []):
        raise ValueError(
            "Notebook must expose its exact CPU setup as the first code cell"
        )
    kernel = document.get("metadata", {}).get("kernelspec", {})
    if kernel.get("name") != "python3" or kernel.get("language") != "python":
        raise ValueError("Notebook requires an explicit Python 3 kernelspec")
    source = "".join(cells[0]["source"])
    archives = list(dataset.glob("*.tar.gz"))
    if len(archives) > 1:
        raise ValueError("Ambiguous upload archives")
    reports = []
    for compressed in (True, False):
        for nested in (False, True):
            with tempfile.TemporaryDirectory(prefix="lifemate-preflight-") as tmp:
                root = Path(tmp)
                mount = root / "input/datasets/synthetic-owner/synthetic-dataset"
                if nested:
                    mount /= "extra-level"
                mount.mkdir(parents=True)
                work = root / "working"
                work.mkdir()
                for index, external_source in enumerate(external_inputs):
                    external = root / "input/kernels/synthetic-owner" / str(index)
                    if nested:
                        external /= "extra-level"

                    def link_or_copy(src, dst):
                        try:
                            os.link(src, dst)
                        except OSError:
                            shutil.copyfile(src, dst)

                    shutil.copytree(
                        external_source, external, copy_function=link_or_copy
                    )
                if archives and compressed:
                    shutil.copy2(archives[0], mount / archives[0].name)
                elif archives:
                    with tarfile.open(archives[0]) as archive:
                        archive.extractall(mount, filter="data")
                elif compressed:
                    with tarfile.open(mount / "training.tar.gz", "w:gz") as archive:
                        for path in dataset.iterdir():
                            if path.name != "dataset-metadata.json":
                                archive.add(path, arcname="payload/" + path.name)
                else:
                    shutil.copytree(
                        dataset,
                        mount / "payload",
                        ignore=shutil.ignore_patterns("dataset-metadata.json"),
                    )
                for index, extra in enumerate(extra_datasets):
                    extra_mount = root / f"input/datasets/synthetic-owner/extra-{index}"
                    if nested:
                        extra_mount /= "extra-level"
                    extra_mount.mkdir(parents=True)
                    extra = Path(extra)
                    extra_archives = list(extra.glob("*.tar.gz"))
                    if len(extra_archives) > 1:
                        raise ValueError("Ambiguous additional input archives")
                    if extra_archives and compressed:
                        shutil.copy2(
                            extra_archives[0], extra_mount / extra_archives[0].name
                        )
                    elif extra_archives:
                        with tarfile.open(extra_archives[0]) as tar:
                            tar.extractall(extra_mount, filter="data")
                    elif compressed:
                        with tarfile.open(extra_mount / "extra.tar.gz", "w:gz") as tar:
                            for item in extra.iterdir():
                                if item.name != "dataset-metadata.json":
                                    tar.add(item, arcname="payload/" + item.name)
                    else:
                        shutil.copytree(
                            extra,
                            extra_mount / "payload",
                            ignore=shutil.ignore_patterns("dataset-metadata.json"),
                        )
                scope = {"__name__": "lifemate_cpu_preflight"}
                old_path = sys.path[:]
                try:
                    with (
                        patch.object(Path, "cwd", return_value=work),
                        patch.dict(os.environ),
                        contextlib.redirect_stdout(io.StringIO()),
                    ):
                        exec(compile(source, "notebook-cpu-setup", "exec"), scope)  # noqa: S102
                finally:
                    sys.path[:] = old_path
                if not scope.get("prepared", {}).get("config"):
                    raise ValueError(
                        "Notebook setup did not construct its runtime configuration"
                    )
                reports.append(
                    {"archive": compressed, "nested": nested, "passed": True}
                )
    return {
        "notebook_sha256": sha256_file(notebook),
        "layouts": reports,
        "model_loaded": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--external-input", type=Path, action="append", default=[])
    parser.add_argument("--extra-dataset", type=Path, action="append", default=[])
    args = parser.parse_args()
    print(
        json.dumps(
            preflight(
                args.notebook,
                args.dataset,
                args.external_input,
                extra_datasets=args.extra_dataset,
            )
        )
    )


if __name__ == "__main__":
    main()
