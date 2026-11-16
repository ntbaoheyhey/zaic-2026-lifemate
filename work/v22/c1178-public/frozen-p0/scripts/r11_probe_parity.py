"""Verify matched R7 gradient artifacts on CPU before advancing the probe ladder."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from r11_mlx_backward_probe import digest

from lifemate.run_io import atomic_json, timestamp


def load_probe(directory, mode):
    report_path = directory / "run.json"
    report = json.loads(report_path.read_text())
    if (
        report.get("status") != "complete"
        or report.get("mode") != mode
        or report.get("gate_pass") is not True
        or report.get("finite_gradients") is not True
        or report.get("updates") != 1
        or report.get("update_audit", {}).get("adapter_only_update") is not True
    ):
        raise ValueError("Probe did not complete its individual gradient/update gate")
    if (
        any(
            not report.get(key)
            for key in (
                "model",
                "model_identity",
                "lora_config",
                "runtime_versions",
                "input_token_sha256",
            )
        )
        or type(report.get("seed")) is not int
    ):
        raise ValueError("Probe model, runtime, adapter, input and seed must be pinned")
    reference, loss = report["reference_loss"], report["loss"]
    if (
        not all(math.isfinite(x) for x in [reference, loss])
        or abs(loss - reference) / max(abs(reference), 1e-12) > 1e-3
    ):
        raise ValueError("Initial loss parity failed")
    gradients_path = directory / "gradients.npz"
    if digest(gradients_path) != report["gradients_sha256"]:
        raise ValueError("Gradient fingerprint changed")
    with np.load(gradients_path, allow_pickle=False) as arrays:
        gradients = {name: arrays[name].astype(np.float64) for name in arrays.files}
    if not gradients or any(
        not name.endswith((".lora_a", ".lora_b"))
        or not value.size
        or not np.isfinite(value).all()
        for name, value in gradients.items()
    ):
        raise ValueError("Expected finite, nonempty adapter gradients")
    norm = math.sqrt(sum(float(np.square(v).sum()) for v in gradients.values()))
    if not norm > 0 or not math.isclose(norm, report["gradient_l2"], rel_tol=1e-6):
        raise ValueError("Gradient norm disagrees with completed report")
    return report, gradients, norm


def compare(control, treatment):
    left, a, norm = load_probe(control, "blanket")
    right, b, _ = load_probe(treatment, "frozen-prefix")
    for key in (
        "layers",
        "tokens",
        "completion_tokens",
        "whole_pair",
        "input",
        "input_sha256",
        "source_sha256",
        "trainable_parameters",
        "model",
        "model_identity",
        "seed",
        "lora_config",
        "runtime_versions",
        "input_token_sha256",
    ):
        if left.get(key) != right.get(key):
            raise ValueError(f"Matched probe identity differs: {key}")
    if a.keys() != b.keys() or any(a[k].shape != b[k].shape for k in a):
        raise ValueError("Matched gradient inventory or shape differs")
    relative = math.sqrt(sum(float(np.square(a[k] - b[k]).sum()) for k in a)) / norm
    loss_relative = abs(left["loss"] - right["loss"]) / max(abs(left["loss"]), 1e-12)
    return {
        "time": timestamp(),
        "control": str(control),
        "treatment": str(treatment),
        "tokens": left["tokens"],
        "layers": left["layers"],
        "gradient_relative_l2": relative,
        "loss_relative_difference": loss_relative,
        "tolerance": 1e-3,
        "gate_pass": relative <= 1e-3 and loss_relative <= 1e-3,
        "quality_claim": False,
        "input_sha256": {
            str(directory / name): digest(directory / name)
            for directory in (control, treatment)
            for name in ("run.json", "gradients.npz")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--treatment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_absolute():
        raise ValueError("Choose a fresh relative parity report")
    result = compare(args.control, args.treatment)
    atomic_json(args.output, result)
    print(json.dumps({k: result[k] for k in ["gate_pass", "gradient_relative_l2"]}))


if __name__ == "__main__":
    main()
