"""Evaluate a verified R5 adapter through the unchanged agent on heldout150.

Use the frozen main control command and stock MLX adapter loader. No model
weights are copied, no loss selects a checkpoint, and no submission is created.
"""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from r11_rationalize import digest, verify_model
from render_fewshot_training import verify_paths
from train_lora import parameter_budget


def verify_export(directory):
    directory = Path(directory)
    if directory.is_absolute():
        raise ValueError("Use a relative adapter directory")
    report_path = directory / "report.json"
    report = json.loads(report_path.read_text())
    verify_paths(report["input_sha256"])
    verify_paths(report["files_sha256"])
    if (
        report.get("status") != "exported-for-agent-evaluation"
        or report.get("quality_claim") is not False
        or report.get("checkpoint_selected") is not False
        or type(report.get("optimizer_steps")) is not int
        or report["optimizer_steps"] <= 0
        or Path(report["model_path"]).is_absolute()
        or verify_model(Path(report["model_path"])) != report["model_identity"]
        or any(
            report["files_sha256"].get(str(directory / name))
            != digest(directory / name)
            for name in ("adapters.safetensors", "adapter_config.json")
        )
    ):
        raise ValueError("Require a verified predetermined R5 adapter export")
    parameter_budget(
        report["recorded_base_parameter_count"],
        report["recorded_asr_parameter_count"],
        report["adapter_parameters"],
    )
    return {
        "directory": str(directory),
        "report_sha256": digest(report_path),
        "report": report,
        "evaluation_source_sha256": digest(__file__),
    }


@contextmanager
def adapter_backend(identity):
    """Install once before any sample; restore the backend factory on all exits."""
    from mlx_lm.tuner.utils import load_adapters

    from lifemate import backends

    original = backends.load_backend
    report = identity["report"]
    loaded = False

    def load(name, model, context_limit, use_prefix_cache=True):
        nonlocal loaded
        if (
            loaded
            or name != "mlx"
            or Path(model).resolve() != Path(report["model_path"]).resolve()
        ):
            raise ValueError("Adapter evaluation requires its pinned MLX base once")
        backend = original(name, model, context_limit, use_prefix_cache)
        backend.model = load_adapters(backend.model, identity["directory"])
        backend.model.eval()
        backend.start_sample()
        loaded = True
        return backend

    with patch.object(backends, "load_backend", load):
        yield


def control_arguments(plan, output):
    output = Path(output)
    if output.is_absolute() or output.exists():
        raise ValueError("Use a fresh relative prediction output")
    command = plan["command"]
    if (
        command[1:4] != ["-m", "lifemate.cli", "infer"]
        or "--resume" in command
        or "--limit" in command
        or command.count("--output") != 1
    ):
        raise ValueError("Require the complete frozen main agent control command")
    result = list(command[3:])
    result[result.index("--output") + 1] = str(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--control-plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    state = json.loads(Path("outputs/train-state.json").read_text())
    if (
        owner.get("session") != "R"
        or owner.get("job") != args.job
        or state.get("user_paused")
    ):
        raise ValueError("Active R and its bounded Mac lock are required")
    plan = json.loads(args.control_plan.read_text())
    verify_paths(plan["input_sha256"])
    heldout_path = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    if plan["input_sha256"].get(str(heldout_path)) != digest(heldout_path):
        raise ValueError("Control plan must pin the frozen agent heldout150")
    ids = json.loads(heldout_path.read_text())["ids"]
    if len(ids) != 150 or len(set(ids)) != 150:
        raise ValueError("Expected exactly150 unique heldout sources")
    identity = verify_export(args.adapter)
    command = control_arguments(plan, args.output)
    from lifemate import cli

    original = cli.run_inference

    def inference(config, rows, root, split, catalog, budget, transcripts, asr):
        if (
            split != "train"
            or config.backend != "mlx"
            or config.controller != "native"
            or len(rows) != 150
            or {r["id"] for r in rows} != set(ids)
        ):
            raise ValueError("R5 adapter evaluation is frozen train-heldout150 only")
        config.r11_adapter = identity
        config.r11_control_plan_sha256 = digest(args.control_plan)
        return original(config, rows, root, split, catalog, budget, transcripts, asr)

    with (
        adapter_backend(identity),
        patch.object(cli, "run_inference", inference),
        patch.object(sys, "argv", ["lifemate", *command]),
    ):
        cli.main()


if __name__ == "__main__":
    main()
