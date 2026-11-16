"""Run bounded, no-update probes against a hash-pinned remote adapter."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

LIGER_WHEEL = "liger_kernel-0.8.5-py3-none-any.whl"
LIGER_SHA256 = "60789cd576af073ab9b192b570d2597fd0cdad489cd62fb44fb16256d43754c9"


def liger_wheel(stage):
    """Fetch only the reviewed public wheel; never unpin a binary for transport."""
    from urllib.request import urlopen

    target = Path(stage) / "vendor" / LIGER_WHEEL
    if not target.exists():
        url = (
            "https://files.pythonhosted.org/packages/8f/73/"
            "9667e4a05457e99ec921380df8d279fbcb8f8e8bd76b033ee0c82bb1d3a0/"
            + LIGER_WHEEL
        )
        with urlopen(url, timeout=60) as response:
            content = response.read(2_000_001)
        if hashlib.sha256(content).hexdigest() != LIGER_SHA256:
            raise ValueError("I11 Liger wheel differs from the reviewed release")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    if sha(target) != LIGER_SHA256:
        raise ValueError("I11 staged Liger wheel changed")
    return target


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def locate_adapter(input_root, pins):
    if not {"adapter_config.json", "adapter_model.safetensors"} <= set(pins):
        raise ValueError("The original B03 adapter identity is incomplete")
    matches = []
    for config in Path(input_root).rglob("adapter_config.json"):
        if all(
            (config.parent / name).is_file() and sha(config.parent / name) == expected
            for name, expected in pins.items()
        ):
            matches.append(config.parent)
    if len(matches) != 1:
        raise ValueError("Require exactly one hash-pinned remote B03 adapter")
    return matches[0]


def probe_spec(plan):
    probes = {
        "I08": (2700, "v208_merge_probe.py"),
        "I09": (1800, "v208_cache_probe.py"),
        "I10": (1800, "v208_cache_probe.py"),
        "F1-I10": (9000, "v208_fit_recheck.py"),
        "I11": (2700, "v208_liger_probe.py"),
        "I12": (10800, "v208_rejection.py"),
        "I19": (3600, "v2010_demo_probe.py"),
        "I20": (3600, "v2010_tool_transfer.py"),
    }
    cap, probe = probes.get(plan.get("initiative"), (0, ""))
    if (
        plan.get("authorization") != "USER PRE-APPROVED v20.6"
        or not 0 < plan.get("hard_wall_seconds", 0) <= cap
        or plan.get("training") is not False
    ):
        raise ValueError("Not an approved bounded no-update probe")
    if plan["initiative"] == "I11" and (
        plan.get("optimizer_updates") != 0
        or plan.get("backward_only") is not True
        or plan.get("packages", {}).get("liger-kernel") != "0.8.5"
    ):
        raise ValueError("I11 requires the pinned backward-only diagnostic")
    return cap, probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    _, probe = probe_spec(plan)
    deadline = time.monotonic() + plan["hard_wall_seconds"] - 100
    stage = Path("/kaggle/temp") / plan["job"]
    stage.mkdir(parents=True, exist_ok=False)
    work = Path("/kaggle/working")
    if set(plan["files"]) != set(plan["pins"]):
        raise ValueError("Input pin inventory changed")
    for name, encoded in plan["files"].items():
        content = base64.b64decode(encoded)
        target = (stage / name).resolve()
        if not target.is_relative_to(stage.resolve()):
            raise ValueError("Input path escapes staging")
        if hashlib.sha256(content).hexdigest() != plan["pins"][name]:
            raise ValueError("Sealed input changed")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    adapter = (
        None
        if plan["initiative"] == "I20"
        else locate_adapter(Path("/kaggle/input"), plan["adapter_sha256"])
    )
    packages = [key + "==" + value for key, value in plan["packages"].items()]
    if plan["initiative"] == "I11":
        packages.remove("liger-kernel==0.8.5")
        packages.append(str(liger_wheel(stage)))
    with (work / "install.log").open("x") as log:
        for command, limit in (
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
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--only-binary=:all:",
                    *packages,
                ],
                900,
            ),
        ):
            subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=min(limit, max(1, deadline - time.monotonic())),
            )
    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer

    base = stage / "base"
    if plan["initiative"] == "I20":
        sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
        from v20_model_download import download_model
        from v2010_tool_transfer import validate_source

        validate_source(plan)
        download_model(plan["model"], base, deadline - 120)
        download_model(plan["adapter_source"], stage / "external", deadline - 120)
        adapter = locate_adapter(stage / "external", plan["adapter_sha256"])
    else:
        snapshot_download(
            plan["model"]["base_model"],
            revision=plan["model"]["base_revision"],
            local_dir=base,
            allow_patterns=["*.json", "*.safetensors", "*.jinja", "*.txt"],
        )
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != plan["template_sha256"]
    ):
        raise ValueError("Native template differs from the frozen B03 recipe")
    if any(
        sha(base / name) != expected for name, expected in plan["base_pins"].items()
    ):
        raise ValueError("Inference base differs from the trained B03 base")
    if plan["initiative"] in {"F1-I10", "I11"}:
        sys.path[:0] = [str(stage / "scripts"), str(stage / "src")]
        from v20_train_core import render_trajectory

        bundle = stage / "bundle"
        config = json.loads((bundle / "config.json").read_text())
        messages = [
            json.loads(line)
            for line in (bundle / "messages.jsonl").read_text().splitlines()
        ]
        if sorted(r["id"] for r in messages) != sorted(config["source_ids"]):
            raise ValueError("Retained F1 source coverage changed")
        rendered = []
        for row in messages:
            tokens = render_trajectory(row["messages"], row["tools"], tokenizer)
            rendered.append(
                {
                    "id": row["id"],
                    "first_current_message": row["first_current_message"],
                    **tokens,
                }
            )
        (bundle / "training.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rendered)
        )
    receipt = {
        "job": plan["job"],
        "model": plan["model"],
        "file_pins": plan["pins"],
        "plan_sha256": sha(args.plan),
        "adapter_sha256": plan["adapter_sha256"],
        "base_pins": plan["base_pins"],
        "training": False,
        "backward_only": plan["initiative"] == "I11",
        "optimizer_updates": 0,
        "liger_wheel_sha256": LIGER_SHA256 if plan["initiative"] == "I11" else None,
        "evaluation_labels_uploaded": False,
        "final_states_uploaded": False,
        "single_gpu_per_process": True,
        "adapter_source": plan.get("adapter_source"),
    }
    (work / "input-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    env = dict(
        os.environ,
        CUDA_VISIBLE_DEVICES="0",
        PYTHONPATH=str(stage / "scripts") + os.pathsep + str(stage / "src"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        PYTHONDONTWRITEBYTECODE="1",
    )
    if plan["initiative"] == "I11":
        env["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    if deadline - time.monotonic() < 120:
        raise RuntimeError("Setup consumed the inference probe budget")
    with (work / "probe.log").open("x") as log:
        subprocess.run(
            [
                sys.executable,
                str(stage / "scripts" / probe),
                "--bundle",
                str(stage / "bundle"),
                "--base",
                str(base),
                "--adapter",
                str(adapter),
                "--output",
                str(work / "probe"),
            ],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=max(1, deadline - time.monotonic()),
        )


if __name__ == "__main__":
    main()
