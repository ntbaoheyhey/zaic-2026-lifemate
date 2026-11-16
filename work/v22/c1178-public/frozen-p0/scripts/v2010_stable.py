"""Fixed v20.9 recipes and resumable, locally scored collapse boundaries."""

from __future__ import annotations

import hashlib
import json
import math
import random
import time
from pathlib import Path

from v20_train_core import cosine_lr

from lifemate.run_io import atomic_json

AUTHORIZATION = "USER-APPROVED v20.10"
CAPS = {
    "S1": 43200,
    "S2": 43200,
    "S3": 28800,
    "S4": 43200,
    "I18": 43200,
    "I23": 43200,
    "I24": 43200,
    "I25": 43200,
}
GUARD = {
    "sources": 800,
    "probe_samples": 20,
    "score_minimum": 30,
    "timeouts_maximum": 4,
    "loss_window": 200,
    "loss_rise_maximum": 0.25,
}


def budget(config):
    if config.get("authorization") == "USER-APPROVED v21":
        return 21600 if config.get("fit_arm") in {"R1", "G3-lite"} else 28800
    return 43200 if config.get("variant") == "G3" else CAPS[config["fit_arm"]]


def evaluation_reserve(config):
    if config.get("authorization") == "USER-APPROVED v21":
        if config.get("fit_arm") == "G3-lite":
            # P4's six hours cover training; public is a separate measurement.
            return 0
        return 5400
    return (
        config["g3_projection"]["public_evaluation_seconds"]
        if config.get("variant") == "G3"
        else 0
    )


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint(config):
    if config.get("authorization") == "USER-APPROVED v21":
        from v21_training import fingerprint as v21_fingerprint

        return v21_fingerprint(config)
    keys = (
        "fit_arm",
        "model",
        "source_ids",
        "messages_sha256",
        "learning_rate",
        "gradient_accumulation",
        "warmup_ratio",
        "grad_clip",
        "epochs",
        "controller",
        "excluded_ancestry",
        "collapse_guard",
        "rank",
    )
    payload = {k: config[k] for k in keys}
    if config.get("initiative") in {"I24", "I25"}:
        payload.update(
            initiative=config["initiative"],
            dose_control_fingerprint=config["dose_control_fingerprint"],
        )
    if config.get("initiative") == "I25":
        payload.update(
            lora_b_to_a_ratio=config["lora_b_to_a_ratio"],
            rates_control_fingerprint=config["rates_control_fingerprint"],
        )
    if config.get("initiative") == "I23":
        payload.update(
            {
                k: config[k]
                for k in (
                    "initiative",
                    "freeze_output_head",
                    "head_control_fingerprint",
                )
            }
        )
    if config.get("initiative") == "I18":
        payload.update(
            {k: config[k] for k in ("initiative", "prefix_support", "warm_start_spec")}
        )
    if config.get("variant") == "G3":
        payload.update(
            {
                k: config[k]
                for k in (
                    "g1_support",
                    "probe_ids",
                    "g3_manifest",
                    "g3_projection",
                    "launch_cutoff",
                )
            }
        )
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def recipe(config, rows):
    if config.get("authorization") == "USER-APPROVED v21":
        from v21_training import recipe as v21_recipe

        return v21_recipe(config, rows)
    if config.get("fit_arm") == "I25":
        from v2010_rates import recipe as rates_recipe

        return rates_recipe(config, rows)
    if "lora_b_to_a_ratio" in config:
        raise ValueError("Unequal factor rates require the registered I25 arm")
    if config.get("fit_arm") == "I24":
        from v2010_dose import recipe as dose_recipe

        return dose_recipe(config, rows)
    if config.get("fit_arm") == "I23":
        from v2010_head import recipe as head_recipe

        return head_recipe(config, rows)
    if config.get("freeze_output_head"):
        raise ValueError("Head freezing requires the registered I23 arm")
    if config.get("variant") == "G3":
        from v2010_g3 import recipe as g3_recipe

        return g3_recipe(config, rows)
    if config.get("fit_arm") == "I18":
        from v2010_tail import recipe as tail_recipe

        return tail_recipe(config, rows)
    arm = config.get("fit_arm")
    if arm not in CAPS or config.get("authorization") != AUTHORIZATION:
        raise ValueError("Require the current authorized stability arm")
    fixed = {
        "variant": "G1",
        "epochs": 2,
        "rank": 64,
        "supervision": "all",
        "parallelism": "single",
        "compact_json": False,
        "lora_input_autocast": True,
        "grad_clip": 1.0,
        "warmup_ratio": 0.05,
        "collapse_guard": GUARD,
        "attempt_cap_seconds": CAPS[arm],
    }
    if any(config.get(k) != v for k, v in fixed.items()):
        raise ValueError("The registered stability recipe or guard changed")
    accumulation = config.get("gradient_accumulation")
    expected_lr = 5e-5 if arm == "S2" else 1e-4
    if config.get("learning_rate") != expected_lr or accumulation not in (1, 16):
        raise ValueError("Unexpected learning rate or effective batch")
    if arm != "S2" and accumulation != 16:
        raise ValueError("S1/S3/S4 require effective batch16")
    if arm == "S2" and (config.get("i13_verdict") == "PASS") != (accumulation == 1):
        raise ValueError("S2 must follow the actual I13 verdict")
    if not 0 < config.get("hard_wall_seconds", 0) <= CAPS[arm]:
        raise ValueError("Segment exceeds the arm cap")
    if config.get("model", {}).get("base_model") != "Qwen/Qwen3-4B-Instruct-2507":
        raise ValueError("Wrong stability base")
    ids = [r["id"] for r in rows]
    excluded = set(config["excluded_ancestry"])
    if not ids or ids != config["source_ids"] or len(set(ids)) != len(ids):
        raise ValueError("Frozen stability source coverage changed")
    if any(r["id"] in excluded or r.get("parent_id") in excluded for r in rows):
        raise ValueError("Held-out ancestry entered stability fitting")
    if arm == "S3" and any(
        r.get("kind") not in {"gold", "B1", "B6"} or r.get("function_masked")
        for r in rows
    ):
        raise ValueError("S3 requires unmasked gold/B1/B6 only")
    if config["controller"].get("timeout") != 30:
        raise ValueError("The watchdog must remain30seconds")
    return {
        "epochs": 2,
        "stop_loss": None,
        "epoch_checkpoints": False,
        "schedule_total_updates": 2 * math.ceil(len(rows) / accumulation),
    }


def source_order(count, epoch):
    order = list(range(count))
    random.Random(2026 + epoch).shuffle(order)
    return order


def groups(count, cursor, accumulation, limit=800):
    if not 0 <= cursor < count or cursor % accumulation:
        raise ValueError("Resume cursor must be an optimizer boundary")
    end = min(count, cursor + limit)
    return [
        list(range(i, min(i + accumulation, end)))
        for i in range(cursor, end, accumulation)
    ]


def update_loss_guard(state, losses):
    if any(not math.isfinite(x) or x < 0 for x in losses):
        state["loss_guard_stop"] = True
        return True
    state["loss_tail"] = (state.get("loss_tail", []) + losses)[-200:]
    if len(state["loss_tail"]) < 200:
        return False
    current = math.fsum(state["loss_tail"]) / 200
    minimum = state.get("loss_running_minimum")
    minimum = current if minimum is None else min(minimum, current)
    state.update(last200_mean_loss=current, loss_running_minimum=minimum)
    state["loss_guard_stop"] = current > 1.25 * minimum
    return state["loss_guard_stop"]


def guard_verdict(quality, state):
    if not quality.get("complete") or quality.get("samples") != 20:
        return "INCOMPLETE_STOP"
    if (
        not math.isfinite(quality["score"])
        or quality["score"] < 30
        or quality["timeouts"] > 4
        or state.get("loss_guard_stop")
    ):
        return "STOP"
    return "CONTINUE"


def train_segment(
    model, optimizer, scaler, trained, config, rows, schedule, output, seconds, resume
):
    import torch
    from peft.helpers import disable_input_dtype_casting
    from v20_g0_cuda import assistant_logits

    started = time.monotonic()
    head_before = None
    if config.get("initiative") == "I23":
        from v2010_head import head_snapshot

        head_before = head_snapshot(model)
    state = {
        "fingerprint": fingerprint(config),
        "epoch": 0,
        "cursor": 0,
        "updates": 0,
        "skips": 0,
        "sources_seen": 0,
        "loss_tail": [],
        "loss_running_minimum": None,
        "loss_guard_stop": False,
        "epoch_loss_sum": 0.0,
        "epoch_sources": 0,
    }
    if resume is not None:
        saved = torch.load(
            resume / "optimizer.pt", map_location="cpu", weights_only=True
        )
        state = saved["state"]
        if state["fingerprint"] != fingerprint(config) or state["loss_guard_stop"]:
            raise ValueError("Resume recipe differs or the parent collapsed")
        optimizer.load_state_dict(saved["optimizer"])
        scaler.load_state_dict(saved["scaler"])
        torch.set_rng_state(saved["cpu_rng"])
        torch.cuda.set_rng_state_all(saved["cuda_rng"])
        del saved
    if config.get("initiative") == "I25":
        from v2010_rates import validate_optimizer

        validate_optimizer(optimizer, trained, config)
    if state["epoch"] >= config["epochs"]:
        raise ValueError("The complete arm must not run again")
    epoch = state["epoch"]
    order = source_order(len(rows), epoch)
    accumulation = config["gradient_accumulation"]
    start_cursor = state["cursor"]
    stop = "guard-boundary"
    v21 = config.get("authorization") == "USER-APPROVED v21"
    for positions in groups(len(rows), start_cursor, accumulation, 240 if v21 else 800):
        if time.monotonic() - started >= seconds - 150:
            stop = "wall-budget"
            break
        lr = cosine_lr(
            state["updates"],
            schedule["schedule_total_updates"],
            peak=config["learning_rate"],
            warmup_ratio=0.05,
        )
        factor_rates = {}
        if config.get("initiative") == "I25":
            from v2010_rates import set_learning_rate

            factor_rates = set_learning_rate(optimizer, lr)
        else:
            for group in optimizer.param_groups:
                group["lr"] = lr
        optimizer.zero_grad(set_to_none=True)
        records, losses = [], []
        for position in positions:
            row = rows[order[position]]
            with disable_input_dtype_casting(model, active=True):
                with torch.autocast("cuda", dtype=torch.float16):
                    logits, targets = assistant_logits(model, row)
                    loss = torch.nn.functional.cross_entropy(logits.float(), targets)
                # Source-mean objective; normalize a short final batch by its real size.
                scaler.scale(loss / len(positions)).backward()
            losses.append(float(loss.detach()))
            records.append(
                {
                    "epoch": epoch + 1,
                    "source": row["id"],
                    "position": position,
                    "loss": losses[-1],
                }
            )
            del logits, targets, loss
        scaler.unscale_(optimizer)
        norm = torch.nn.utils.clip_grad_norm_(list(trained.values()), 1.0)
        previous_scale = scaler.get_scale()
        scaler.step(optimizer)
        scaler.update()
        skipped = scaler.get_scale() < previous_scale
        state["skips"] += int(skipped)
        state["updates"] += int(not skipped)
        state["sources_seen"] += len(positions)
        state["cursor"] = positions[-1] + 1
        state["epoch_sources"] += len(positions)
        state["epoch_loss_sum"] += math.fsum(losses)
        if v21:
            from v21_training import update_loss

            collapsed = update_loss(state, losses)
        else:
            collapsed = update_loss_guard(state, losses)
        with (output / "steps.jsonl").open("a") as stream:
            for record in records:
                record.update(
                    updates=state["updates"],
                    skipped=skipped,
                    lr=lr,
                    grad_norm=float(norm),
                    scale=scaler.get_scale(),
                    batch_sources=len(positions),
                    seconds=time.monotonic() - started,
                    **factor_rates,
                )
                stream.write(json.dumps(record) + "\n")
        with (output / "loss-guard.jsonl").open("a") as stream:
            stream.write(
                json.dumps(
                    {
                        k: state.get(k)
                        for k in (
                            "sources_seen",
                            "last200_mean_loss",
                            "loss_running_minimum",
                            "loss_guard_stop",
                        )
                    }
                )
                + "\n"
            )
        if collapsed:
            stop = "collapse-loss"
            break
    epoch_complete = state["cursor"] == len(rows)
    head_receipt = {}
    if head_before is not None:
        head_after = head_snapshot(model)
        if head_after != head_before:
            raise ValueError("Frozen vocabulary head changed during fitting")
        head_receipt = {"frozen_head": {"before": head_before, "after": head_after}}
    progress = {
        **head_receipt,
        "epoch": epoch + 1,
        "sources": state["epoch_sources"],
        "segment_sources": state["cursor"] - start_cursor,
        "complete": epoch_complete,
        "status": stop,
        "mean_train_loss": state["epoch_loss_sum"] / max(1, state["epoch_sources"]),
        "updates": state["updates"],
        "skipped_steps": state["skips"],
        "guard": dict(state),
    }
    if epoch_complete:
        state.update(epoch=epoch + 1, cursor=0, epoch_sources=0, epoch_loss_sum=0.0)
    optimizer.zero_grad(set_to_none=True)
    torch.save(
        {
            "optimizer": optimizer.state_dict(),
            "scaler": scaler.state_dict(),
            "state": state,
            "cpu_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all(),
        },
        output / "optimizer.pt",
    )
    model.save_pretrained(output / "adapter", safe_serialization=True)
    progress["adapter_sha256"] = {
        p.name: sha(p) for p in (output / "adapter").iterdir() if p.is_file()
    }
    progress.update(
        seconds=time.monotonic() - started,
        source_config=config,
        next_position={"epoch": state["epoch"], "cursor": state["cursor"]},
    )
    atomic_json(output / "training.json", progress)
    pins = {
        str(p.relative_to(output)): sha(p) for p in output.rglob("*") if p.is_file()
    }
    atomic_json(
        output / "resume-receipt.json",
        {
            "fingerprint": state["fingerprint"],
            "files_sha256": pins,
            "next_position": progress["next_position"],
            "requires_local_guard": True,
            "epoch_complete": epoch_complete,
        },
    )
    return progress
