"""Audio-led v21 training contracts and locally scored checkpoint selection."""

from __future__ import annotations

import hashlib
import json
import math
import unicodedata

AUTHORIZATION = "USER-APPROVED v21"
PROBE_RULE = {
    "sources": 240,
    "probe_samples": 20,
    "relative_floor": 0.75,
    "consecutive_low": 2,
    "timeouts_stop": 8,
    "divergence_factor": 3.0,
}
ARMS = {
    "C1": (1676, 2.5e-5, 4),
    "C2": (1178, 2.5e-5, 4),
    "C3": (3163, 2e-5, 16),
    "R1": (2282, 2.5e-5, 4),
}


def paired_noise_contract(rows):
    pairs = {}
    for row in rows:
        parent, kind = row.get("parent_id"), row.get("kind")
        if (
            not isinstance(parent, str)
            or not parent.startswith("train_")
            or kind not in {"gold", "zipformer"}
            or row.get("function_masked")
            or row["id"] != parent + (":zipformer" if kind == "zipformer" else "")
        ):
            raise ValueError("R1 requires original clean/noisy train pairs")
        pair = pairs.setdefault(parent, {})
        if kind in pair:
            raise ValueError("Duplicate clean/noisy pair member")
        pair[kind] = row
    for pair in pairs.values():
        if set(pair) != {"gold", "zipformer"}:
            raise ValueError("R1 requires equal clean/noisy source coverage")
        if "messages" in pair["gold"]:
            clean, noisy = pair["gold"], pair["zipformer"]
            if clean["tools"] != noisy["tools"] or [
                m for m in clean["messages"] if m["role"] != "user"
            ] != [m for m in noisy["messages"] if m["role"] != "user"]:
                raise ValueError("R1 noise changed observations or gold targets")


def heldout_exclusion(panels, original_rows):
    """Exclude all three dev panels and duplicate-transcript source ancestors."""
    expected = {"A152": 152, "H150": 150, "T100": 100}
    if set(panels) != set(expected) or any(
        len(ids) != len(set(ids)) or len(ids) != expected[name]
        for name, ids in panels.items()
    ):
        raise ValueError("Require the complete A152, H150 and T100 dev panels")
    by_id = {row["id"]: row for row in original_rows}
    selected = {sid for ids in panels.values() for sid in ids}
    if not selected <= by_id.keys():
        raise ValueError("Dev panels must contain original train sources")
    normalize = lambda text: " ".join(
        unicodedata.normalize("NFC", text).lower().split()
    )
    texts = {normalize(by_id[sid]["audio_text"]) for sid in selected}
    return sorted(
        selected
        | {row["id"] for row in original_rows if normalize(row["audio_text"]) in texts}
    )


def fingerprint(config):
    ignored = {"job", "hard_wall_seconds", "resume_directory", "warm_start_directory"}
    payload = {k: v for k, v in config.items() if k not in ignored}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def recipe(config, rows):
    arm = config.get("fit_arm")
    if arm == "G3-lite":
        from v21_g3_lite import recipe as final_recipe

        return final_recipe(config, rows)
    if arm not in ARMS or config.get("authorization") != AUTHORIZATION:
        raise ValueError("Require a registered v21 continuation arm")
    count, lr, accumulation = ARMS[arm]
    expected = {
        "variant": "G1",
        "epochs": 1,
        "rank": 64,
        "supervision": "all",
        "parallelism": "single",
        "compact_json": False,
        "lora_input_autocast": True,
        "grad_clip": 1.0,
        "warmup_ratio": 0.05,
        "learning_rate": lr,
        "gradient_accumulation": accumulation,
        "collapse_guard": PROBE_RULE,
        "attempt_cap_seconds": 21600 if arm == "R1" else 28800,
    }
    if any(config.get(k) != v for k, v in expected.items()):
        raise ValueError("The v21 training recipe or probe rule changed")
    ids = [r["id"] for r in rows]
    excluded = set(config["excluded_ancestry"])
    panels = config.get("heldout_panels", {})
    if set(panels) != {"A152", "H150", "T100"} or any(
        len(panels[name]) != count or not set(panels[name]) <= excluded
        for name, count in {"A152": 152, "H150": 150, "T100": 100}.items()
    ):
        raise ValueError("All A152/H150/T100 ancestry must be explicitly excluded")
    if len(ids) != count or len(set(ids)) != count or ids != config["source_ids"]:
        raise ValueError("The frozen v21 source coverage changed")
    if any(r["id"] in excluded or r.get("parent_id") in excluded for r in rows):
        raise ValueError("Held-out ancestry entered v21 fitting")
    if any(sid.startswith(("public_", "private_")) for sid in ids):
        raise ValueError("Test sources cannot enter fitting")
    if arm == "C2" and any(
        r.get("kind") not in {"gold", "B1", "B6"} or r.get("function_masked")
        for r in rows
    ):
        raise ValueError("C2 requires the exact unmasked gold/B1/B6 set")
    if arm == "R1":
        paired_noise_contract(rows)
    spec = config["warm_start_spec"]
    parent = {"C3": "v20-f1-b-01", "R1": "v20-i18-seg01"}.get(arm, "v20-i13-lr-b-01")
    if spec.get("job") != parent or spec.get("alpha") != 1:
        raise ValueError("Wrong v21 initialization")
    if arm == "C3" and spec.get("adapter_directory") != "epoch-006/fit/adapter":
        raise ValueError("C3 requires the fitted epoch6 checkpoint")
    if (
        config["model"].get("base_model") != "Qwen/Qwen3-4B-Instruct-2507"
        or config["controller"].get("timeout") != 30
    ):
        raise ValueError("Wrong base or inference watchdog")
    if not 0 < config.get("hard_wall_seconds", 0) <= expected["attempt_cap_seconds"]:
        raise ValueError("Arm exceeds its registered time cap")
    return {
        "epochs": 1,
        "stop_loss": None,
        "epoch_checkpoints": False,
        "schedule_total_updates": math.ceil(count / accumulation),
    }


def update_loss(state, losses):
    """Track noisy loss without the old running-minimum stop bias."""
    if any(not math.isfinite(value) for value in losses):
        state["loss_guard_stop"] = True
        state["loss_stop_reason"] = "nonfinite-loss"
        return True
    state["loss_tail"] = (state.get("loss_tail", []) + losses)[-200:]
    current = math.fsum(state["loss_tail"]) / len(state["loss_tail"])
    state["last200_mean_loss"] = current
    if state.get("first_checkpoint_loss") is None and state["sources_seen"] >= 240:
        state["first_checkpoint_loss"] = current
    first = state.get("first_checkpoint_loss")
    state["loss_guard_stop"] = first is not None and current > 3.0 * first
    if state["loss_guard_stop"]:
        state["loss_stop_reason"] = "three-times-first-checkpoint-loss"
    return state["loss_guard_stop"]


def select(history, quality, job, state):
    """Use local full H20 scores; no evaluation labels enter Kaggle inputs."""
    if (
        quality.get("complete") is not True
        or quality.get("expected") != 20
        or not math.isfinite(quality.get("score", float("nan")))
    ):
        raise ValueError("Incomplete probe requires diagnosis before selection")
    if any(row["job"] == job for row in history):
        raise ValueError("Never score the same checkpoint twice")
    current = {
        "job": job,
        "score": quality["score"],
        "timeouts": quality["timeouts"],
        "sources_seen": state["sources_seen"],
        "loss": state.get("last200_mean_loss"),
    }
    rows = history + [current]
    best = max(row["score"] for row in rows)
    low = 0
    for row in reversed(rows):
        if row["score"] >= 0.75 * best:
            break
        low += 1
    reason = None
    if state.get("loss_guard_stop"):
        reason = state.get("loss_stop_reason", "true-divergence")
    elif current["timeouts"] >= 8:
        reason = "probe-timeouts"
    elif low >= 2:
        reason = "two-consecutive-low-probes"
    ranked = sorted(rows, key=lambda row: (-row["score"], -row["sources_seen"]))
    selected = ranked[:2]
    return {
        "guard_status": "STOP" if reason else "CONTINUE",
        "stop_reason": reason,
        "probe_history": rows,
        "best_probe": selected[0],
        "second_probe": selected[1] if len(selected) > 1 else None,
        "second_a152_required": len(selected) > 1
        and selected[0]["score"] - selected[1]["score"] <= 3,
        "retained_jobs": list(dict.fromkeys([row["job"] for row in selected] + [job])),
    }
