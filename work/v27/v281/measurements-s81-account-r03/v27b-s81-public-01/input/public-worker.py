"""Execute one private, bounded public-audio shard after its frozen G1 gate."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import signal
import subprocess
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path

ASR_METADATA_NAMES = frozenset(
    {
        "tokenizer_config.json",
        "config.json",
        "tokenizer.json",
        "processor_config.json",
        "generation_config.json",
        "chat_template.jinja",
        "preprocessor_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
        "vocab.json",
        "merges.txt",
        "normalizer.json",
    }
)


def asr_metadata(plan):
    """Retain the measured ASR metadata; mounted weights remain external."""
    encoded_spec = plan["files"].get("spec.json")
    spec = (
        json.loads(base64.b64decode(encoded_spec, validate=True))
        if encoded_spec
        else {}
    )
    expected = {
        "asr/" + name: value
        for name, value in spec.get("asr_sha256", {}).items()
        if name in ASR_METADATA_NAMES
    }
    actual = {name for name in plan["files"] if name.startswith("asr/")}
    if actual != set(expected):
        raise ValueError("Public ASR metadata is missing or contains unapproved files")
    result = {}
    for name, pin in expected.items():
        content = base64.b64decode(plan["files"][name], validate=True)
        if hashlib.sha256(content).hexdigest() != pin or plan["pins"].get(name) != pin:
            raise ValueError("Public ASR metadata differs from measured ASR2")
        result[name] = content
    return result


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_plan(plan):
    paired = plan.get("paired_shard")
    if paired is not None:
        if (
            not isinstance(paired, dict)
            or "paired_shard" in paired
            or plan.get("authorization") != "USER-APPROVED v22-A"
            or plan.get("index") != 0
            or paired.get("index") != 1
            or any(
                plan.get(key) != paired.get(key)
                for key in (
                    "authorization",
                    "model",
                    "packages",
                    "files",
                    "pins",
                    "hard_wall_seconds",
                )
            )
            or not plan.get("input_manifest_sha256")
            or not paired.get("input_manifest_sha256")
            or plan["input_manifest_sha256"] == paired["input_manifest_sha256"]
        ):
            raise ValueError(
                "Paired public shards need the same frozen stack and disjoint inputs"
            )
        validate_plan(paired)
    if (
        plan.get("authorization")
        not in {"USER-APPROVED v20.8", "USER-APPROVED v21", "USER-APPROVED v22-A"}
        or plan.get("training") is not False
        or plan.get("mode") != "public-audio"
        or plan.get("promotion") is not False
        or type(plan.get("hard_wall_seconds")) is not int
        or not 0 < plan["hard_wall_seconds"] <= 14400
        or type(plan.get("index")) is not int
        or plan["index"] not in (0, 1)
        or plan.get("samples") != 317
        or set(plan["files"]) != set(plan["pins"])
        or not {"spec.json", "reference.json", "scripts/v208_public.py"}
        <= set(plan["pins"])
    ):
        raise ValueError("Require a bounded inference-only G1 public shard")
    for name, encoded in plan["files"].items():
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or not (
                name.startswith(("scripts/", "src/"))
                or name in {"spec.json", "reference.json"}
                or name in {"asr/" + item for item in ASR_METADATA_NAMES}
            )
            or hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest()
            != plan["pins"][name]
        ):
            raise ValueError("Public source snapshot changed or contains data")
    asr_metadata(plan)
    reference = json.loads(base64.b64decode(plan["files"]["reference.json"]))
    if (plan["authorization"] == "USER-APPROVED v22-A") != (
        reference.get("measurement_policy") == "v22-public-measurement"
    ):
        raise ValueError("v22 public authorization differs from its reference")
    if (plan["authorization"] == "USER-APPROVED v21") != (
        reference.get("measurement_policy") == "v21-audio-public"
    ):
        raise ValueError("Public authorization differs from its measured reference")
    if reference.get("final_training") == "G3":
        caps = reference.get("public_shard_caps_seconds", [])
        if (
            len(caps) != 2
            or any(type(cap) is not int or not 0 < cap <= 14400 for cap in caps)
            or plan["hard_wall_seconds"] > caps[plan["index"]]
        ):
            raise ValueError("Public shard exceeds its reserved G3 budget")


def extract_input(archive, destination):
    """Only ordinary pinned input files enter the fresh Kaggle temp directory."""
    destination = Path(destination).resolve()
    with tarfile.open(archive, "r:gz") as stream:
        members = stream.getmembers()
        names = set()
        for member in members:
            target = (destination / member.name).resolve()
            if (
                not member.isfile()
                or Path(member.name).is_absolute()
                or ".." in Path(member.name).parts
                or not target.is_relative_to(destination)
                or member.name in names
            ):
                raise ValueError("Unsafe or duplicate public archive entry")
            names.add(member.name)
        if "manifest.json" not in names:
            raise ValueError("Public archive has no immutable manifest")
        destination.mkdir(parents=True, exist_ok=False)
        for member in members:
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with stream.extractfile(member) as source, target.open("xb") as output:
                import shutil

                shutil.copyfileobj(source, output)


def _stage_public_input(input_root, destination, plan):
    """Accept either exact archive bytes or Kaggle's expanded pinned files."""
    input_root, destination = Path(input_root), Path(destination)
    archives = [
        p
        for p in input_root.rglob("*public-input.tar.gz")
        if sha(p) == plan["input_archive_sha256"]
    ]
    manifest_hash = plan.get("input_manifest_sha256")
    if archives:
        if len(archives) != 1:
            raise ValueError("Require one pinned private public-input archive")
        extract_input(archives[0], destination)
        if (
            manifest_hash is not None
            and sha(destination / "manifest.json") != manifest_hash
        ):
            raise ValueError("Public archive manifest changed")
        return
    if not manifest_hash:
        raise ValueError("Expanded public input needs a pinned manifest")
    manifests = [
        p for p in input_root.rglob("manifest.json") if sha(p) == manifest_hash
    ]
    if len(manifests) != 1:
        raise ValueError("Require one exact expanded public manifest")
    manifest = manifests[0]
    source_root = manifest.parent.resolve()
    files = json.loads(manifest.read_text())["files_sha256"]
    if not files or "manifest.json" in files:
        raise ValueError("Invalid expanded public file inventory")
    checked = []
    for name, expected in files.items():
        source = (source_root / name).resolve()
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or not source.is_relative_to(source_root)
            or not source.is_file()
            or sha(source) != expected
        ):
            raise ValueError("Expanded public input changed or escaped its root")
        checked.append((name, source))
    destination.mkdir(parents=True, exist_ok=False)
    import shutil

    for name, source in [*checked, ("manifest.json", manifest)]:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def bound_public_manifest(raw, plan):
    """Bind unchanged public inputs to an explicitly authorized A measurement."""
    binding = plan.get("v26_input_binding")
    if binding is None:
        return raw
    if (
        plan.get("v26_authorization")
        not in {"USER-APPROVED v26-A A3", "USER-APPROVED v26-A A4"}
        or set(binding) != {"reference_sha256", "spec_sha256"}
        or hashlib.sha256(raw).hexdigest() != plan["input_manifest_sha256"]
    ):
        raise ValueError("Require A authorization and the pinned original manifest")
    manifest = json.loads(raw)
    if (
        any(manifest.get(key) != value for key, value in binding.items())
        or manifest.get("training_eligible") is not False
        or manifest.get("index") != plan["index"]
        or manifest.get("samples") != 317
        or manifest.get("count") != 2
    ):
        raise ValueError("Original public manifest differs from its source contract")
    for key, name in (
        ("reference_sha256", "reference.json"),
        ("spec_sha256", "spec.json"),
    ):
        raw_contract = base64.b64decode(plan["files"][name], validate=True)
        if hashlib.sha256(raw_contract).hexdigest() != plan["pins"][name]:
            raise ValueError("Changed public contract is not pinned")
        manifest[key] = plan["pins"][name]
    return (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()


def stage_public_input(input_root, destination, plan):
    _stage_public_input(input_root, destination, plan)
    path = Path(destination) / "manifest.json"
    original = path.read_bytes()
    bound = bound_public_manifest(original, plan)
    if "v26_input_binding" not in plan:
        return None
    path.write_bytes(bound)
    return {
        "index": plan["index"],
        "original_manifest_sha256": hashlib.sha256(original).hexdigest(),
        "bound_manifest_sha256": hashlib.sha256(bound).hexdigest(),
        "original_contract": plan["v26_input_binding"],
        "bound_contract": {
            "reference_sha256": plan["pins"]["reference.json"],
            "spec_sha256": plan["pins"]["spec.json"],
        },
        "input_file_pins_unchanged": True,
    }


def run_commands(commands, deadline, env):
    """Start both ordinal shards before waiting, each on its own physical GPU."""
    processes, logs = [], []
    try:
        for index, command, log_path in commands:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log = log_path.open("x")
            logs.append(log)
            process = subprocess.Popen(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                env={**env, "CUDA_VISIBLE_DEVICES": str(index)},
                start_new_session=True,
            )
            processes.append(process)
        for process in processes:
            code = process.wait(timeout=max(1, deadline - time.monotonic()))
            if code:
                raise subprocess.CalledProcessError(code, process.args)
    finally:
        for process in processes:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                except ProcessLookupError:
                    pass
        for log in logs:
            log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    validate_plan(plan)
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    seconds = plan["hard_wall_seconds"]
    if plan.get("finish_by"):
        finish = datetime.fromisoformat(plan["finish_by"])
        if finish.tzinfo is None:
            raise ValueError("Public finish_by requires an explicit timezone")
        seconds = min(seconds, finish.timestamp() - time.time())
    if seconds <= 100:
        raise ValueError("Public calendar deadline expired before worker setup")
    deadline = time.monotonic() + seconds - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    for name, encoded in plan["files"].items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(encoded, validate=True))
    sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
    from v208_g1_eval_worker import locate_training, stage_asr
    from v208_public import require_reference

    reference = json.loads((stage / "reference.json").read_text())
    spec = require_reference(reference, stage / "spec.json", stage)
    if plan["packages"] != reference["packages"] or plan["model"] != reference["model"]:
        raise ValueError("Public dependencies/base differ from the measured G1 run")
    input_bindings = [
        stage_public_input(Path("/kaggle/input"), stage / "public-input", plan)
    ]
    if "paired_shard" in plan:
        input_bindings.append(
            stage_public_input(
                Path("/kaggle/input"), stage / "public-input-p1", plan["paired_shard"]
            )
        )
    training = locate_training(
        "/kaggle/input", spec, flat_destination=stage / "retained-training"
    )
    soup_training = None
    if "soup" in spec:
        from v23_soup import second_spec

        soup_training = locate_training(
            "/kaggle/input", second_spec(spec), flat_destination=stage / "soup-training"
        )
    asr = stage_asr("/kaggle/input", stage / "asr", spec["asr_sha256"])
    work = Path("/kaggle/working")
    with (work / "install.log").open("x") as log:
        for command, cap in (
            (
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "uninstall",
                    "-y",
                    "torchao",
                    "causal-conv1d",
                ],
                120,
            ),
            (
                [sys.executable, "-m", "pip", "install", "--only-binary=:all:"]
                + [key + "==" + value for key, value in plan["packages"].items()],
                900,
            ),
        ):
            subprocess.run(
                command,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=min(cap, max(1, deadline - time.monotonic())),
            )
    from transformers import AutoTokenizer
    from v20_model_download import download_model

    base = stage / "base"
    download_model(plan["model"], base, min(deadline - 1200, time.monotonic() + 900))
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != reference["template_sha256"]
    ):
        raise ValueError("Public native template differs from G1")
    (work / "input-provenance.json").write_text(
        json.dumps(
            {
                "job": plan["job"],
                "plan_sha256": sha(args.plan),
                "file_pins": plan["pins"],
                "training": False,
                "input_archive_sha256": plan["input_archive_sha256"],
                "reference_sha256": sha(stage / "reference.json"),
                "single_gpu_per_process": True,
                "gpu_shards": 2 if "paired_shard" in plan else 1,
                "input_bindings": [item for item in input_bindings if item],
            },
            indent=2,
        )
        + "\n"
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
    )
    commands = []
    for index in range(2 if "paired_shard" in plan else 1):
        destination = work / f"p{index}" if "paired_shard" in plan else work
        command = [sys.executable, str(stage / "scripts/v208_public.py"), "run"]
        for key, value in {
            "bundle": stage / ("public-input-p1" if index else "public-input"),
            "reference": stage / "reference.json",
            "spec": stage / "spec.json",
            "repo": stage,
            "training": training,
            "base": base,
            "asr": asr,
            "output": destination / "public.jsonl",
        }.items():
            command.extend(["--" + key, str(value)])
        if soup_training is not None:
            command.extend(["--soup-training", str(soup_training)])
        commands.append((index, command, destination / "public.log"))
    run_commands(commands, deadline, env)


if __name__ == "__main__":
    main()
