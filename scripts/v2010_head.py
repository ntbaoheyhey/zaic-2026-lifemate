"""I23: preserve the initialized output adapter while fitting the same S1 body."""

from __future__ import annotations

import hashlib


def recipe(config, rows):
    from v2010_stable import fingerprint
    from v2010_stable import recipe as stable_recipe

    if (
        config.get("initiative") != "I23"
        or config.get("freeze_output_head") is not True
    ):
        raise ValueError("I23 requires an explicitly frozen head")
    if config.get("warm_start_directory") or config.get("warm_start_spec"):
        raise ValueError("I23 starts from base, never from a trained head")
    if not config.get("resume_directory") and config["hard_wall_seconds"] > 14400:
        raise ValueError("The I23 pilot must fit within four hours")
    control = dict(config, fit_arm="S1")
    for key in ("initiative", "freeze_output_head", "head_control_fingerprint"):
        control.pop(key)
    if fingerprint(control) != config["head_control_fingerprint"]:
        raise ValueError("I23 changed the retained S1 recipe or source order")
    return stable_recipe(control, rows)


def head_parameters(model):
    head = {
        name: parameter
        for name, parameter in model.named_parameters()
        if ".lm_head.lora_" in name
    }
    suffixes = {name.split(".lm_head.", 1)[1] for name in head}
    if suffixes != {"lora_A.default.weight", "lora_B.default.weight"} or len(head) != 2:
        raise ValueError("Expected exactly the two retained lm_head LoRA factors")
    return head


def freeze_head(model):
    import torch

    head = head_parameters(model)
    if any(not torch.isfinite(parameter).all() for parameter in head.values()):
        raise ValueError("Nonfinite vocabulary-head adapter")
    if any(torch.count_nonzero(p).item() for n, p in head.items() if ".lora_B." in n):
        raise ValueError("Never freeze or reset an already-trained output head")
    for parameter in head.values():
        parameter.requires_grad_(False)
    return head_snapshot(model)


def head_snapshot(model):
    import torch

    head = head_parameters(model)
    if any(p.requires_grad or p.grad is not None for p in head.values()):
        raise ValueError("The vocabulary-head adapter must be frozen")
    if any(torch.count_nonzero(p).item() for n, p in head.items() if ".lora_B." in n):
        raise ValueError("Frozen head must retain a zero update")
    return {
        n: hashlib.sha256(p.detach().cpu().contiguous().numpy().tobytes()).hexdigest()
        for n, p in head.items()
    }


def pilot_pass(report):
    quality = report["h20"]
    return (
        report["sources_seen"] >= 800
        and report["guard_status"] == "CONTINUE"
        and quality.get("complete") is True
        and quality.get("score", -1) >= 40
        and quality.get("execution_errors") == 0
        and quality.get("timeouts", 21) <= 4
    )
