"""Data-driven v22 training with exact resumes and asynchronous checkpoints."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import random
import time
from pathlib import Path

from v20_train_core import cosine_lr
from v22_data import validate_sources

from lifemate.run_io import atomic_json


def load_arm(path, name):
    arm = json.loads(Path(path).read_text())[name]
    if type(arm["final_all_data"]) is not bool:
        raise ValueError("Declare whether the arm uses all train data")
    if any(k.endswith("_ALL") for k in arm["datasets"]) and not arm["final_all_data"]:
        raise ValueError("All-data pools require final_all_data=true")
    return arm


def fingerprint(arm, pins):
    return hashlib.sha256(
        json.dumps({"arm": arm, "pools": pins}, sort_keys=True).encode()
    ).hexdigest()


def epoch_rows(arm, pools, epoch, excluded):
    """Sample each replay pool without replacement, then shuffle the whole epoch."""
    rows = []
    rng = random.Random(f"{arm['seed']}:{epoch}")
    if arm.get("paired_rft"):
        values = pools.get("RFT_MIX", [])
        if (
            not arm["final_all_data"]
            or arm["datasets"] != {"RFT_MIX": len(values)}
            or not values
            or len(values) % 2
        ):
            raise ValueError("Paired RFT needs its complete even-sized mixed pool")
        validate_sources(values, excluded, final_all_data=True)
        pairs = []
        for offset in range(0, len(values), 2):
            pair = values[offset : offset + 2]
            keys = [row["id"].split(":", 3) for row in pair]
            if (
                any(len(key) != 4 or key[0] != "rftmix" for key in keys)
                or {key[1] for key in keys} != {"normal", "rewarded"}
                or keys[0][2] != keys[1][2]
                or keys[0][2] != f"{offset // 2:08d}"
            ):
                raise ValueError("Mixed RFT pair identity or ratio changed")
            pairs.append(pair)
        rng.shuffle(pairs)
        return [{**row, "dataset": "RFT_MIX"} for pair in pairs for row in pair]
    for name, count in arm["datasets"].items():
        values = pools[name]
        if not arm["final_all_data"]:
            values = [r for r in values if r.get("parent_id") not in excluded]
        selected = values if count == "all" else rng.sample(values, count)
        validate_sources(selected, excluded, final_all_data=arm["final_all_data"])
        rows.extend({**r, "dataset": name} for r in selected)
    rng.shuffle(rows)
    return rows


def training_epoch_rows(config, pools, epoch):
    """Retain the current epoch's source order across an explicit noise switch."""
    rows = epoch_rows(config["arm"], pools, epoch, set(config["excluded_ancestry"]))
    order = config.get("epoch_order_override", {})
    if order.get("epoch") != epoch:
        return rows
    by_id = {(r["dataset"], r["id"]): r for r in rows}
    keys = [tuple(key) for key in order["keys"]]
    if len(keys) != len(by_id) or set(keys) != set(by_id):
        raise ValueError("Noise-switch epoch order differs from the pinned sources")
    return [by_id[key] for key in keys]


def resumed_state(config, saved):
    """Keep optimizer progress; remap only a declared noisy-pool transition."""
    expected = fingerprint(config["arm"], config["pool_pins"])
    state = copy.deepcopy(saved)
    if state["fingerprint"] == expected:
        return state
    if config.get("wave_transition"):
        from v24_wave import resume_state

        return resume_state(config, state)
    if config.get("synth_pool_transition"):
        from v23_synth_train import resume_synth_state

        return resume_synth_state(config, state)
    transition = config.get("noisy_pool_transition", {})
    source_arm = transition.get("from_arm", config["arm"])
    if (
        transition.get("to_fingerprint") != expected
        or state["fingerprint"] != transition.get("from_fingerprint")
        or {k: state[k] for k in ("epoch", "cursor", "sources_seen")}
        != transition.get("from_position")
        or fingerprint(source_arm, transition.get("from_pool_pins", {}))
        != state["fingerprint"]
        or {k: v for k, v in source_arm.items() if k != "seed"}
        != {k: v for k, v in config["arm"].items() if k != "seed"}
    ):
        raise ValueError("Exact resume requires the same arm and input hashes")
    state.update(transition["to_position"], fingerprint=expected)
    return state


def probe_stop(history, *, score_drop=True):
    """Only completed H20 measurements may trigger the two v22 probe stops."""
    best, low = 0.0, 0
    for result in history:
        if not result.get("complete"):
            continue
        score = result["value"]
        best = max(best, score)
        low = low + 1 if score < 0.6 * best else 0
        if result["timeouts"] >= 8:
            return "H20-timeouts"
        if score_drop and low >= 2:
            return "two-consecutive-low-H20"
    return None


def batch_positions(cursor, count, accumulation, sources_seen, checkpoint_interval=480):
    remaining = checkpoint_interval - sources_seen % checkpoint_interval
    return list(range(cursor, min(count, cursor + accumulation, cursor + remaining)))


def checkpoint_due(config, sources_seen, *, epoch_end):
    interval = config.get("checkpoint_interval", 480)
    offset = config.get("checkpoint_source_offset", 0)
    # A wave's first checkpoint is its 720-source pilot, even across an epoch.
    return (sources_seen - offset) % interval == 0 or (
        epoch_end and not config.get("wave_pilot")
    )


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe_history(work, previous=()):
    rows = list(previous)
    # Read in source order: a slow or failed earlier probe cannot reorder stops.
    for queue in sorted((work / "evaluation-queue").glob("*.json")):
        summary = work / "evaluation" / queue.stem / "H20.summary.json"
        failed = summary.with_name("H20.failed.json")
        if summary.exists():
            rows.append(json.loads(summary.read_text()))
        elif not failed.exists():
            break
    return rows


def planned_updates(arm, pools, excluded, *, checkpoint_interval=480):
    """Count update boundaries, including checkpoint and epoch remainders."""
    sources, updates = 0, 0
    budget = arm.get("source_budget")
    epoch = 0
    while epoch < (arm["epochs"] or (math.inf if budget else 2)):
        count = len(epoch_rows(arm, pools, epoch, excluded))
        if count == 0:
            raise ValueError("Training epoch is empty")
        cursor = 0
        while cursor < count:
            positions = batch_positions(
                cursor,
                count,
                arm["gradient_accumulation"],
                sources,
                checkpoint_interval,
            )
            if budget is not None:
                positions = positions[: budget - sources]
                if not positions:
                    return updates
            cursor = positions[-1] + 1
            sources += len(positions)
            updates += 1
        epoch += 1
    return updates


def initial_adapter(config, resume):
    """An explicit base initializer creates a fresh LoRA; resumes still restore it."""
    if resume:
        return Path(resume) / "adapter"
    if config["arm"]["init"] == "base":
        if config.get("init_adapter"):
            raise ValueError("A base initialization cannot import a trained adapter")
        return None
    return Path(config["init_adapter"])


def remaining_sources(arm, state, start_sources, segment_limit):
    limits = []
    if segment_limit is not None:
        limits.append(segment_limit - (state["sources_seen"] - start_sources))
    if arm.get("source_budget") is not None:
        limits.append(arm["source_budget"] - state["sources_seen"])
    return max(0, min(limits)) if limits else None


def save_checkpoint(model, optimizer, scaler, state, config, work, *, epoch_end, final):
    import torch

    name = f"c{state['sources_seen']:08d}"
    folder = work / "checkpoints" / name
    if not folder.exists():
        final_folder = folder
        folder = folder.with_name(".creating-" + name)
        folder.mkdir(parents=True)
        optimizer.zero_grad(set_to_none=True)
        model.save_pretrained(folder / "adapter", safe_serialization=True)
        torch.save(
            {
                "optimizer": optimizer.state_dict(),
                "scaler": scaler.state_dict(),
                "state": state,
                "cpu_rng": torch.get_rng_state(),
                "cuda_rng": torch.cuda.get_rng_state_all(),
                "python_rng": random.getstate(),
            },
            folder / "optimizer.pt",
        )
        adapter_pins = {
            p.name: sha(p) for p in (folder / "adapter").iterdir() if p.is_file()
        }
        atomic_json(
            folder / "training.json",
            {
                "state": state,
                "epoch_end": epoch_end,
                "adapter_sha256": adapter_pins,
                "final_all_data": config["arm"]["final_all_data"],
            },
        )
        (folder / "input-provenance.json").write_bytes(
            (work / "input-provenance.json").read_bytes()
        )
        atomic_json(
            folder / "resume-receipt.json",
            {
                "fingerprint": state["fingerprint"],
                "next_position": {
                    k: state[k] for k in ("epoch", "cursor", "sources_seen")
                },
                "files_sha256": {
                    str(p.relative_to(folder)): sha(p)
                    for p in folder.rglob("*")
                    if p.is_file()
                },
            },
        )
        folder.rename(final_folder)
        folder = final_folder
    atomic_json(
        work / "latest.json",
        {
            "checkpoint": name,
            "path": str(folder),
            "sources_seen": state["sources_seen"],
            "epoch": state["epoch"],
            "cursor": state["cursor"],
        },
    )
    queue = work / "evaluation-queue" / (name + ".json")
    old = json.loads(queue.read_text()) if queue.exists() else {}
    panels = ["H20", "A152", "H150"] if epoch_end or final else ["H20"]
    if final and config.get("pilot_panels"):
        panels = list(config["pilot_panels"])
    if config.get("synth_hold_bundle"):
        panels.append("SYNTH_HOLD")
    atomic_json(
        queue,
        {
            "checkpoint": name,
            "sources_seen": state["sources_seen"],
            "epoch_end": epoch_end or old.get("epoch_end", False),
            "final": final or old.get("final", False),
            "public_requested": state["sources_seen"]
            in config.get("public_checkpoint_sources", [])
            or old.get("public_requested", False),
            "panels": sorted(set(panels + old.get("panels", []))),
            "panel_order": ["H20", "A152", "SYNTH_HOLD", "H150"]
            if config.get("pilot_panels")
            else ["H20", "SYNTH_HOLD", "A152", "H150"],
        },
    )
    # Only the latest resume needs optimizer tensors; adapters are pruned by the
    # evaluator after it has finished reading them and identified the best H20.
    for path in (work / "checkpoints").glob("*/optimizer.pt"):
        if path.parent != folder:
            path.unlink()
    return folder


def train(config, base, work, seconds, *, resume=None, max_sources=None):
    import torch
    from p2_training_runtime import configure_training_attention
    from peft import LoraConfig, TaskType, get_peft_model
    from peft.helpers import disable_input_dtype_casting
    from transformers import AutoModelForCausalLM
    from v20_g0_cuda import (
        align_adapter_inputs,
        assistant_logits,
        module_names,
        restore_adapter,
    )

    started = time.monotonic()
    arm = config["arm"]
    for name, path in config["pools"].items():
        if name in arm["datasets"] and sha(path) != config["pool_pins"][name]:
            raise ValueError("Training pool differs from its recorded hash")
    pools = {
        name: [json.loads(line) for line in Path(path).read_text().splitlines()]
        for name, path in config["pools"].items()
        if name in arm["datasets"]
    }
    for rows in pools.values():
        # REPLAY contains both ancestries; filter for a dev arm before validating.
        validate_sources(rows, [], final_all_data=True)
    seed = arm["seed"]
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    model = AutoModelForCausalLM.from_pretrained(
        base,
        local_files_only=True,
        dtype=torch.float16,
        device_map={"": 0},
        **configure_training_attention("memory-efficient"),
    )
    modules = module_names(
        [
            name
            for name, module in model.named_modules()
            if isinstance(module, torch.nn.Linear)
        ]
    )
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=64,
            lora_alpha=128,
            lora_dropout=0,
            target_modules=modules,
            bias="none",
        ),
    )
    initializer = initial_adapter(config, resume)
    if initializer is not None:
        restore_adapter(model, initializer)
    align_adapter_inputs(model)
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False
    model.train()
    trained = [p for p in model.parameters() if p.requires_grad]
    for parameter in trained:
        parameter.data = parameter.data.float()
    optimizer = torch.optim.AdamW(trained, lr=arm["learning_rate"], weight_decay=0)
    scaler = torch.amp.GradScaler("cuda")
    state = {
        "fingerprint": fingerprint(arm, config["pool_pins"]),
        "epoch": 0,
        "cursor": 0,
        "updates": 0,
        "attempted_updates": 0,
        "skips": 0,
        "sources_seen": 0,
        "training_seconds": 0.0,
        "nonfinite_loss": False,
    }
    if resume:
        saved = torch.load(
            Path(resume) / "optimizer.pt", map_location="cpu", weights_only=True
        )
        state = resumed_state(config, saved["state"])
        optimizer.load_state_dict(saved["optimizer"])
        scaler.load_state_dict(saved["scaler"])
        torch.set_rng_state(saved["cpu_rng"])
        torch.cuda.set_rng_state_all(saved["cuda_rng"])
        random.setstate(saved["python_rng"])
        del saved
    start_sources, initial_seconds = state["sources_seen"], state["training_seconds"]
    interval = config.get("checkpoint_interval", 480)
    offset = config.get("checkpoint_source_offset", 0)
    output_log = work / f"training-from-{start_sources:08d}.jsonl"
    rows = training_epoch_rows(config, pools, state["epoch"])
    if state["cursor"] == len(rows):
        state.update(epoch=state["epoch"] + 1, cursor=0)
        rows = training_epoch_rows(config, pools, state["epoch"])
    schedule = config.get("planned_updates") or planned_updates(
        arm, pools, set(config["excluded_ancestry"]), checkpoint_interval=interval
    )
    stop, epoch_end = "segment-time-cap", False
    while arm["epochs"] is None or state["epoch"] < arm["epochs"]:
        elapsed = time.monotonic() - started
        if (
            elapsed >= seconds - 150
            or config.get("charged_seconds", 0) + elapsed
            >= arm["time_cap_hours"] * 3600 - 150
        ):
            break
        remaining = remaining_sources(arm, state, start_sources, max_sources)
        if remaining == 0:
            stop = (
                "source-budget-complete"
                if state["sources_seen"] == arm.get("source_budget")
                else "segment-source-limit"
            )
            break
        stop_reason = None
        if arm.get("probe_stops_enabled", True):
            stop_reason = probe_stop(
                probe_history(work, config.get("prior_probes", ())),
                score_drop=config.get("probe_score_drop_stop", True),
            )
        if stop_reason or state["nonfinite_loss"]:
            stop = stop_reason or "nonfinite-loss"
            break
        positions = batch_positions(
            state["cursor"],
            len(rows),
            arm["gradient_accumulation"],
            state["sources_seen"] - offset,
            interval,
        )
        if remaining is not None:
            positions = positions[:remaining]
        lr = cosine_lr(
            state["attempted_updates"] - config.get("lr_schedule_offset", 0),
            schedule,
            peak=arm["learning_rate"],
            warmup_ratio=arm["warmup_ratio"],
        )
        for group in optimizer.param_groups:
            group["lr"] = lr
        optimizer.zero_grad(set_to_none=True)
        losses = []
        for position in positions:
            row = rows[position]
            with disable_input_dtype_casting(model, active=True):
                with torch.autocast("cuda", dtype=torch.float16):
                    logits, targets = assistant_logits(model, row)
                    loss = torch.nn.functional.cross_entropy(logits.float(), targets)
                value = float(loss.detach())
                if not math.isfinite(value):
                    state["nonfinite_loss"] = True
                    break
                scaler.scale(loss / len(positions)).backward()
            losses.append(value)
            del logits, targets, loss
        if state["nonfinite_loss"]:
            optimizer.zero_grad(set_to_none=True)
            stop = "nonfinite-loss"
            break
        scaler.unscale_(optimizer)
        norm = torch.nn.utils.clip_grad_norm_(trained, 1.0)
        previous_scale = scaler.get_scale()
        scaler.step(optimizer)
        scaler.update()
        skipped = scaler.get_scale() < previous_scale
        state["skips"] += int(skipped)
        state["updates"] += int(not skipped)
        state["attempted_updates"] += 1
        state["sources_seen"] += len(positions)
        state["cursor"] = positions[-1] + 1
        epoch_end = state["cursor"] == len(rows)
        with output_log.open("a") as stream:
            stream.write(
                json.dumps(
                    {
                        "sources": [
                            rows[i]["dataset"] + ":" + rows[i]["id"] for i in positions
                        ],
                        "losses": losses,
                        "lr": lr,
                        "grad_norm": float(norm),
                        "skipped": skipped,
                        "epoch": state["epoch"],
                        "cursor": state["cursor"],
                        "sources_seen": state["sources_seen"],
                        "elapsed_seconds": time.monotonic() - started,
                    }
                )
                + "\n"
            )
        if epoch_end:
            state["epoch"] += 1
            state["cursor"] = 0
            rows = training_epoch_rows(config, pools, state["epoch"])
        state["training_seconds"] = initial_seconds + time.monotonic() - started
        if checkpoint_due(config, state["sources_seen"], epoch_end=epoch_end):
            save_checkpoint(
                model,
                optimizer,
                scaler,
                copy.deepcopy(state),
                config,
                work,
                epoch_end=epoch_end,
                final=False,
            )
    else:
        stop = "epochs-complete"
    state["training_seconds"] = initial_seconds + time.monotonic() - started
    checkpoint = save_checkpoint(
        model,
        optimizer,
        scaler,
        copy.deepcopy(state),
        config,
        work,
        epoch_end=epoch_end,
        final=True,
    )
    result = {
        "stop": stop,
        "state": state,
        "checkpoint": str(checkpoint),
        "segment_sources": state["sources_seen"] - start_sources,
    }
    atomic_json(work / f"segment-from-{start_sources:08d}.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("config", "base", "work"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--max-sources", type=int)
    args = parser.parse_args()
    print(
        json.dumps(
            train(
                json.loads(args.config.read_text()),
                args.base,
                args.work,
                args.seconds,
                resume=args.resume,
                max_sources=args.max_sources,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
