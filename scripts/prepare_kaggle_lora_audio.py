"""Add a small private adapter input to an immutable Kaggle audio control."""

import argparse
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

from cuda_latency import digest
from cuda_lora_audio import verify_adapter
from kaggle_preflight import preflight


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def prepare(
    control,
    source,
    handoff,
    model_id,
    job_id,
    output,
    *,
    account=None,
    owner=None,
    control_dataset_source=None,
):
    control, source, output = map(Path, (control, source, output))
    if (account is None) != (owner is None):
        raise ValueError("Account and owner must be selected together after claiming")
    if account is not None and account not in {f"acc{i}" for i in range(1, 8)}:
        raise ValueError("Select an account from the shared v7.2 pool")
    if owner is not None and (not owner or "/" in owner):
        raise ValueError("Expected the selected account's owner name only")
    if control_dataset_source is not None and (
        control_dataset_source.count("/") != 1
        or not all(control_dataset_source.split("/"))
    ):
        raise ValueError("Control dataset source must be owner/slug")
    if output.exists():
        raise ValueError("Use a fresh output; never replace a previous run")
    model = next(m for m in handoff["models"] if m["id"] == model_id)
    remote = model["kaggle_source"]
    if remote.get("artifact") != "peft-adapter" or not remote.get("private"):
        raise ValueError("A private verified PEFT handoff is required")
    spec = {
        "model_id": model_id,
        "base_model": model["base_model"],
        "base_revision": model["base_revision"],
        "checkpoint": model["selected_checkpoint"],
        "peft_version": "0.21.2",
        **{
            key: remote[key]
            for key in (
                "path",
                "files_sha256",
                "training_run_path",
                "training_run_sha256",
            )
        },
    }
    _, audit = verify_adapter(source, spec)
    previous = json.loads((control / "run.json").read_text())
    notebook_path = control / "kernel/notebook.ipynb"
    if digest(notebook_path) != previous["notebook_sha256"]:
        raise ValueError("Control notebook changed since its recorded preflight")
    notebook = json.loads(notebook_path.read_text())
    metadata = json.loads((control / "kernel/kernel-metadata.json").read_text())
    owner = owner or metadata["id"].split("/")[0]
    if control_dataset_source is not None:
        if len(metadata["dataset_sources"]) != 1:
            raise ValueError("Rebinding requires exactly one frozen control input")
        metadata["dataset_sources"] = [control_dataset_source]
    dataset_slug = "zaic26-" + job_id + "-adapter"
    payload = output / "adapter-payload"
    payload.mkdir(parents=True)
    files = [spec["training_run_path"]] + [
        str(Path(spec["path"]) / name) for name in spec["files_sha256"]
    ]
    for relative in files:
        target = payload / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / relative, target)
    license_path = Path(model["fp16_merged"]) / "LICENSE"
    if digest(license_path) != model["sha256"]["fp16_merged"]["LICENSE"]:
        raise ValueError("Upstream license differs from B's verified handoff")
    shutil.copy2(license_path, payload / "LICENSE")
    write(payload / "adapter-spec.json", spec)
    dataset = output / "dataset"
    dataset.mkdir()
    with tarfile.open(dataset / "adapter-input.tar.gz", "w:gz") as archive:
        archive.add(payload, arcname="payload")
    write(
        dataset / "dataset-metadata.json",
        {
            "title": dataset_slug,
            "id": owner + "/" + dataset_slug,
            "licenses": [{"name": "other"}],
            "description": "Private original-train LoRA artifact; upstream Apache-2.0 model license applies. No evaluation labels or final states.",
        },
    )
    adapter_script = Path(__file__).with_name("cuda_lora_audio.py").read_text()
    spec_json = json.dumps(spec, ensure_ascii=False, sort_keys=True)
    extra = f"""
# The original control input and inference files above remain unchanged.
import tarfile
ADAPTER_SPEC = json.loads({spec_json!r})
ADAPTER_SOURCE = {adapter_script!r}
matches = []
for candidate in INPUT.rglob("adapter-spec.json"):
    if json.loads(candidate.read_text()) == ADAPTER_SPEC:
        matches.append(candidate.parent)
if not matches:
    for archive_path in INPUT.rglob("*.tar.gz"):
        if archive_path.name not in {{"adapter-input.tar.gz", "extra.tar.gz"}}:
            continue
        with tarfile.open(archive_path) as archive:
            if "payload/adapter-spec.json" not in archive.getnames():
                continue
            candidate_spec = json.load(archive.extractfile("payload/adapter-spec.json"))
            if candidate_spec != ADAPTER_SPEC:
                continue
            destination = TEMP / "adapter-input"
            if destination.exists():
                raise ValueError("Duplicate adapter input archives")
            destination.mkdir()
            archive.extractall(destination, filter="data")
            matches.append(destination / "payload")
if len(matches) != 1:
    raise ValueError("Expected exactly one hash-bound private adapter input")
adapter_root = matches[0]
script_path = PACKAGE / "scripts/cuda_lora_audio.py"
if script_path.exists():
    raise ValueError("Control already has an adapter entrypoint")
script_path.write_text(ADAPTER_SOURCE)
(PACKAGE / "llm-adapter.json").write_text(json.dumps(ADAPTER_SPEC))
manifest = json.loads((PACKAGE / "package.json").read_text())
if (manifest["model"]["repo_id"], manifest["model"]["revision"]) != (ADAPTER_SPEC["base_model"], ADAPTER_SPEC["base_revision"]):
    raise ValueError("Adapter base differs from the frozen control")
for relative in ["scripts/cuda_lora_audio.py", "llm-adapter.json"]:
    manifest["files_sha256"][relative] = sha256_file(PACKAGE / relative)
manifest["llm_adapter"] = ADAPTER_SPEC
(PACKAGE / "package.json").write_text(json.dumps(manifest))
adapter_scope = {{"__name__": "lifemate_adapter_preflight", "__file__": str(script_path)}}
sys.path.insert(0, str(PACKAGE / "scripts"))
exec(compile(ADAPTER_SOURCE, str(script_path), "exec"), adapter_scope)
adapter_scope["verify_adapter"](adapter_root, ADAPTER_SPEC)
env["LIFEMATE_LORA_INPUT"] = str(adapter_root)
env["LIFEMATE_LORA_STARTUP"] = str(WORK / "llm-adapter-startup.jsonl")
ENTRYPOINT = "cuda_lora_audio.py"
"""
    setup = "".join(notebook["cells"][0]["source"])
    setup = setup.replace(previous["id"], job_id)
    notebook["cells"][0]["source"] = (setup + extra).splitlines(keepends=True)
    install = "".join(notebook["cells"][1]["source"])
    install += '\nimport importlib.metadata\nassert importlib.metadata.version("peft") == "0.21.2", "Preserve the control package versions"\n'
    notebook["cells"][1]["source"] = install.splitlines(keepends=True)
    metadata.update(
        id=owner + "/notebook-zaic26-" + job_id,
        title="[Notebook]ZAIC26_" + job_id.replace("-", "_"),
        dataset_sources=[*metadata["dataset_sources"], owner + "/" + dataset_slug],
        is_private=True,
    )
    kernel = output / "kernel"
    kernel.mkdir()
    write(kernel / "notebook.ipynb", notebook)
    write(kernel / "kernel-metadata.json", metadata)
    check = preflight(
        kernel / "notebook.ipynb", control / "dataset", extra_datasets=[dataset]
    )
    record = {
        "id": job_id,
        "status": "prepared-not-submitted",
        "account": account or previous["account"],
        "platform": "kaggle",
        "gpu": "Tesla T4 x2",
        "dtype": "float16",
        "samples": 152,
        "control": previous["id"],
        "control_notebook_sha256": previous["notebook_sha256"],
        "notebook_sha256": check["notebook_sha256"],
        "adapter_spec": spec,
        "adapter_audit": audit,
        "adapter_entrypoint_sha256": hashlib.sha256(
            adapter_script.encode()
        ).hexdigest(),
        "preflight_layouts": len(check["layouts"]),
        "source_transfer": "Only four hash-bound adapter/provenance files via authorized owner CLI; original base is downloaded on Kaggle.",
        "change": "Only LLM: pinned original Qwen3.5-4B plus PEFT adapter; identical ASR2, original control inference sources, input IDs, controller, warmup and watchdog.",
        "model_loaded_on_mac": False,
        "private": True,
    }
    write(output / "run.json", record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("control", "source", "handoff", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--account", choices=[f"acc{i}" for i in range(1, 8)])
    parser.add_argument("--owner")
    parser.add_argument("--control-dataset-source")
    args = parser.parse_args()
    result = prepare(
        args.control,
        args.source,
        json.loads(args.handoff.read_text()),
        args.model_id,
        args.job_id,
        args.output,
        account=args.account,
        owner=args.owner,
        control_dataset_source=args.control_dataset_source,
    )
    print(json.dumps({k: result[k] for k in ("id", "status", "preflight_layouts")}))
