"""Freeze audited E5 train bundles and private CUDA notebooks; no upload."""

import hashlib
import json
import shutil
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cell(source):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


def prepare(source_job, job_id, account):
    source = Path("outputs/kaggle") / source_job / "dataset-02"
    target = Path("outputs/kaggle") / job_id / "dataset"
    if target.exists():
        raise ValueError("Preserve existing dataset; use a new job ID")
    manifest = json.loads((source / "manifest.json").read_text())
    for name, expected in manifest["files_sha256"].items():
        if digest(source / name) != expected:
            raise ValueError("Source training bundle changed")
    shutil.copytree(source, target)
    shutil.copy2("scripts/verify_hf_snapshot.py", target)
    manifest["files_sha256"]["verify_hf_snapshot.py"] = digest(
        target / "verify_hf_snapshot.py"
    )
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    job = Path("kaggle/jobs") / job_id
    job.mkdir(exist_ok=False)
    slug = "lifemate-" + job_id
    old = Path("kaggle/jobs") / source_job
    notebook = json.loads((old / "notebook.ipynb").read_text())
    notebook["cells"][1] = cell(f'''import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

WORK = Path.cwd()
INPUT = WORK.parent / "input"
manifests = list(INPUT.rglob("manifest.json"))
assert len(manifests) == 1
BUNDLE = WORK / "training-job"
MODEL = WORK.parent / "temp" / "{job_id}" / "hf-model"
OUTPUT = WORK / "lora-result"
shutil.copytree(manifests[0].parent, BUNDLE)
config = json.loads((BUNDLE / "config.json").read_text())
ACCOUNT = "{account}"
''')
    notebook["cells"][2] = cell("""subprocess.run(
    [sys.executable, "-m", "pip", "install", "-r", str(BUNDLE / "requirements.txt")],
    check=True,
)
import torch
import transformers
from huggingface_hub import HfApi, snapshot_download

assert torch.cuda.is_available()
print({"account": ACCOUNT, "gpu": torch.cuda.get_device_name(0),
       "gpu_count": torch.cuda.device_count(), "bf16": (torch.cuda.get_device_capability(0)[0] >= 8),
       "dtype": "bfloat16" if (torch.cuda.get_device_capability(0)[0] >= 8) else "float16",
       "cuda": torch.version.cuda, "torch": torch.__version__,
       "transformers": transformers.__version__, "lr": config["learning_rate"]})
info = HfApi().model_info(config["model"]["repo_id"],
                        revision=config["model"]["revision"], files_metadata=True)
snapshot_download(config["model"]["repo_id"], revision=config["model"]["revision"],
                  local_dir=MODEL,
                  allow_patterns=["*.json", "*.safetensors", "*.txt", "*.jinja",
                                  "README.md", "LICENSE*"])
sys.path.insert(0, str(BUNDLE))
from verify_hf_snapshot import verify_snapshot

verified = verify_snapshot(MODEL, info, repo_id=config["model"]["repo_id"],
                           revision=config["model"]["revision"])
(MODEL / "download-manifest.json").write_text(json.dumps({**config["model"], **verified}))
print({"verified_model_files": len(verified["files_sha256"]), "revision": info.sha})
with (WORK / "requirements-measured.txt").open("x") as output:
    subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=output, check=True)
""")
    for c in notebook["cells"]:
        if c["cell_type"] == "code":
            compile("".join(c["source"]), "notebook", "exec")
    (job / "notebook.ipynb").write_text(
        json.dumps(notebook, ensure_ascii=False, indent=1) + "\n"
    )
    kernel = json.loads((old / "kernel-metadata.json").read_text())
    kernel.update(
        id=f"<KAGGLE_OWNER>/notebook-zaic26-{job_id}",
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        dataset_sources=[f"<KAGGLE_OWNER>/{slug}"],
    )
    (job / "kernel-metadata.json").write_text(json.dumps(kernel, indent=2) + "\n")
    dataset = json.loads((old / "dataset-metadata.json").read_text())
    dataset.update(
        id=f"<KAGGLE_OWNER>/{slug}", title="[Dataset]ZAIC26_" + job_id.replace("-", "_")
    )
    (job / "dataset-metadata.json").write_text(json.dumps(dataset, indent=2) + "\n")
    (job / "upload-files.txt").write_text(
        f"Dataset root: {target}\n"
        + "\n".join(sorted(p.name for p in target.iterdir()))
        + "\n"
    )
    text = (old / "README.md").read_text()
    text = text.replace(source_job, job_id).replace("dataset-02/", "dataset/")
    text += "\nV5: checkpoint tải trên Kaggle, kiểm SHA256/LFS và Git blob theo đúng commit HF; không upload weights Mac.\n"
    (job / "README.md").write_text(text)
    return {"job_id": job_id, "account": account, "dataset": str(target)}


if __name__ == "__main__":
    for args in (
        ("t6k-lora-e5-main", "k3-e5-lr1e4-v5-01", "acc2"),
        ("t6k-lora-e5-lr5e5", "k3-e5-lr5e5-v5-01", "acc3"),
    ):
        print(json.dumps(prepare(*args)))
