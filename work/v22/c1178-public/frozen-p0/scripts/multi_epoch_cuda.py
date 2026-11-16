"""Opt-in training core; no model loading, launch, evaluation or selection.

The legacy CLI is unchanged. Callers must obtain a training-ticket approval and
verify model/data provenance first. CPU tests do not establish CUDA readiness.
AMP consumes skipped groups, as in train_lora_cuda (not the P2 retry policy).
Only complete accumulation boundaries are checkpointed. A journal ahead of the
chosen checkpoint is rejected, never truncated or replayed silently.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import random
import shutil
import tempfile
from contextlib import nullcontext
from pathlib import Path

from autopilot_state import locked
from multi_epoch_plan import (
    advance,
    initial_cursor,
    next_group,
    restore_cursor,
    restore_plan,
)
from train_lora_cuda import completion_loss
from train_lora_cuda import digest as _sha


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _tensor_sha(value):
    import torch

    raw = value.detach().cpu().contiguous().view(-1).view(torch.uint8)
    return hashlib.sha256(raw.numpy().tobytes()).hexdigest()


def _sync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _append(path, row):
    with path.open("a") as stream:
        stream.write(_json(row) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _read_journal(path):
    return (
        [json.loads(line) for line in path.read_text().splitlines()]
        if path.exists()
        else []
    )


def _row(plan, cursor, applied):
    group = next_group(plan, cursor)
    after = advance(plan, cursor, optimizer_applied=applied)
    return {
        "attempt": after.attempted_updates,
        "epoch": group.epoch,
        "pair_ids": [plan.example_ids[i] for i in group.indices],
        "source_ids": [plan.source_ids[i] for i in group.indices],
        "lr": group.learning_rate,
        "optimizer_applied": applied,
        "cursor": after.to_dict(),
    }


def _validate_journal(plan, rows, cursor):
    current = initial_cursor(plan)
    for row in rows:
        if (
            next_group(plan, current) is None
            or type(row.get("optimizer_applied")) is not bool
        ):
            raise ValueError("Invalid exposure journal")
        if row != _row(plan, current, row["optimizer_applied"]):
            raise ValueError("Exposure journal differs from plan")
        current = advance(plan, current, optimizer_applied=row["optimizer_applied"])
    if current != cursor:
        raise ValueError("Exposure journal does not reach checkpoint cursor")


def _publish(path, *, identity, plan, cursor, rows, model, optimizer, scaler):
    import torch

    if path.exists():
        raise FileExistsError(path)
    temporary = Path(tempfile.mkdtemp(prefix=f".{path.name}-", dir=path.parent))
    try:
        state = {
            "trainable": {
                n: p.detach().cpu().clone()
                for n, p in model.named_parameters()
                if p.requires_grad
            },
            "optimizer": optimizer.state_dict(),
            "scaler": scaler.state_dict(),
            "python_rng": random.getstate(),
            "torch_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all()
            if torch.cuda.is_available()
            else [],
        }
        torch.save(state, temporary / "state.pt")
        metadata = {
            "version": 1,
            "identity": identity,
            "plan": plan.to_dict(),
            "cursor": cursor.to_dict(),
            "journal": rows,
            "state_sha256": _sha(temporary / "state.pt"),
        }
        (temporary / "checkpoint.json").write_text(_json(metadata) + "\n")
        for file in temporary.iterdir():
            _sync(file)
        os.rename(temporary, path)
        _sync(path.parent)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def _restore(path, *, identity, plan, model, optimizer, scaler, journal):
    import torch

    metadata = json.loads((path / "checkpoint.json").read_text())
    if set(metadata) != {
        "version",
        "identity",
        "plan",
        "cursor",
        "journal",
        "state_sha256",
    }:
        raise ValueError("Missing checkpoint metadata")
    if metadata["version"] != 1 or metadata["identity"] != identity:
        raise ValueError("Checkpoint identity changed")
    if (
        restore_plan(metadata["plan"]) != plan
        or _sha(path / "state.pt") != metadata["state_sha256"]
    ):
        raise ValueError("Checkpoint plan/state integrity mismatch")
    cursor = restore_cursor(plan, metadata["cursor"])
    if path.name != f"attempt-{cursor.attempted_updates:06d}":
        raise ValueError("Checkpoint name/cursor mismatch")
    rows = metadata["journal"]
    _validate_journal(plan, rows, cursor)
    actual_rows = _read_journal(journal)
    if len(actual_rows) > len(rows) or rows[: len(actual_rows)] != actual_rows:
        raise ValueError("Stale checkpoint or altered run journal")
    # Only the last record may be missing after a crash between rename and append.
    if len(rows) - len(actual_rows) > 1:
        raise ValueError("Missing run journal history")
    state = torch.load(path / "state.pt", map_location="cpu", weights_only=True)
    if set(state) != {
        "trainable",
        "optimizer",
        "scaler",
        "python_rng",
        "torch_rng",
        "cuda_rng",
    }:
        raise ValueError("Missing optimizer/scaler/RNG/tensor state")
    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if set(state["trainable"]) != set(trained):
        raise ValueError("Changed trainable tensor names")
    for name, value in state["trainable"].items():
        target = trained[name]
        if (
            value.shape != target.shape
            or value.dtype != target.dtype
            or not torch.isfinite(value).all()
        ):
            raise ValueError("Invalid trainable tensor")
    saved_opt = state["optimizer"]
    expected_ids = optimizer.state_dict()["param_groups"][0]["params"]
    if (
        set(saved_opt) != {"state", "param_groups"}
        or len(saved_opt["param_groups"]) != 1
    ):
        raise ValueError("Missing optimizer structure")
    if saved_opt["param_groups"][0]["params"] != expected_ids:
        raise ValueError("Changed optimizer parameter order")
    expected_group = optimizer.state_dict()["param_groups"][0]
    expected_group["lr"] = rows[-1]["lr"] if rows else plan.peak_lr
    if saved_opt["param_groups"][0] != expected_group:
        raise ValueError("Changed optimizer hyperparameters")
    if set(saved_opt["state"]) != (
        set(expected_ids) if cursor.successful_updates else set()
    ):
        raise ValueError("Missing optimizer moments")
    for ident, target in zip(expected_ids, trained.values(), strict=True):
        if not cursor.successful_updates:
            break
        moments = saved_opt["state"][ident]
        if (
            set(moments) != {"step", "exp_avg", "exp_avg_sq"}
            or moments["step"].item() != cursor.successful_updates
        ):
            raise ValueError("Optimizer step/moments disagree with cursor")
        for key in ("exp_avg", "exp_avg_sq"):
            value = moments[key]
            if (
                value.shape != target.shape
                or value.dtype != target.dtype
                or not torch.isfinite(value).all()
            ):
                raise ValueError("Invalid optimizer moments")
    if set(state["scaler"]) != set(scaler.state_dict()):
        raise ValueError("Missing scaler state")
    if any(
        type(v) not in (int, float) or not math.isfinite(v) or v < 0
        for v in state["scaler"].values()
    ):
        raise ValueError("Invalid scaler values")
    for key in ("scale", "growth_factor", "backoff_factor", "growth_interval"):
        if key in state["scaler"] and state["scaler"][key] <= 0:
            raise ValueError("Invalid scaler factor")
    # Validate all restore operations against throwaway state before mutation.
    copy.deepcopy(optimizer).load_state_dict(saved_opt)
    copy.deepcopy(scaler).load_state_dict(state["scaler"])
    random.Random().setstate(state["python_rng"])
    torch.Generator().set_state(state["torch_rng"])
    if len(state["cuda_rng"]) != (
        torch.cuda.device_count() if torch.cuda.is_available() else 0
    ):
        raise ValueError("CUDA RNG device topology changed")
    for value in state["cuda_rng"]:
        if value.dtype != torch.uint8 or value.ndim != 1:
            raise ValueError("Invalid CUDA RNG state")
    with torch.no_grad():
        for name, target in trained.items():
            target.copy_(state["trainable"][name])
    optimizer.load_state_dict(saved_opt)
    scaler.load_state_dict(state["scaler"])
    random.setstate(state["python_rng"])
    torch.set_rng_state(state["torch_rng"])
    if state["cuda_rng"]:
        torch.cuda.set_rng_state_all(state["cuda_rng"])
    for row in rows[len(actual_rows) :]:
        _append(journal, row)
    return cursor, rows


def train_epochs(
    model,
    examples,
    plan,
    *,
    output,
    checkpoint_attempts,
    provenance,
    loss_reduction="sequence_mean",
    device="cpu",
    dtype=None,
    scaler=None,
    resume=None,
    stop_after=None,
):
    """Execute a preapproved immutable plan, with no evaluation/early stopping.

    Examples are ordered (token-list, completion-offset) tuples. Checkpoint and
    stop boundaries count attempts, including skips. Resume requires the same
    output journal; artifacts from legacy one-epoch trainers are not accepted.
    Model construction/initial RNG seeding belong to the caller. Restore resets
    RNG after construction. CUDA numerical and memory parity need later gates.

    sequence_mean preserves the legacy mean of row means. token_mean weights
    each row by its completion-token count within the accumulation group.
    Reduction is immutable run/checkpoint identity; older unspecified identities
    are rejected, including otherwise compatible sequence-mean checkpoints.
    """
    if type(loss_reduction) is not str or loss_reduction not in (
        "sequence_mean",
        "token_mean",
    ):
        raise ValueError("Unknown loss reduction")
    import torch

    plan = restore_plan(plan.to_dict())
    boundaries = list(checkpoint_attempts)
    if (
        plan.lr_implementation != "cuda"
        or not boundaries
        or boundaries != sorted(set(boundaries))
        or any(
            type(i) is not int or not 0 <= i <= plan.total_groups for i in boundaries
        )
        or boundaries[-1] != plan.total_groups
        or (stop_after is not None and stop_after not in boundaries)
        or not provenance
    ):
        raise ValueError(
            "Explicit CUDA plan, provenance and predetermined boundaries required"
        )
    examples = list(examples)
    if len(examples) != len(plan.example_ids):
        raise ValueError("Example membership differs from plan")
    for tokens, offset in examples:
        if (
            not isinstance(tokens, list)
            or any(type(x) is not int or x < 0 for x in tokens)
            or type(offset) is not int
            or not 0 < offset < len(tokens) <= 16384
        ):
            raise ValueError("Invalid complete token example")
    target_counts = [len(tokens) - offset for tokens, offset in examples]
    device = torch.device(device)
    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if not trained or any(p.dtype != torch.float32 for p in trained.values()):
        raise ValueError("Nonempty FP32 trainable tensors required")
    frozen = {n: p for n, p in model.named_parameters() if not p.requires_grad}
    fixed = frozen | {"buffer:" + n: p for n, p in model.named_buffers()}
    versions = {n: p._version for n, p in fixed.items()}
    optimizer = torch.optim.AdamW(trained.values(), lr=plan.peak_lr, weight_decay=0)
    scaler = (
        scaler
        if scaler is not None
        else torch.amp.GradScaler(device.type, enabled=dtype == torch.float16)
    )
    identity = {
        "plan": plan.sha256,
        "provenance": provenance,
        "loss_reduction": loss_reduction,
        "examples": hashlib.sha256(_json(examples).encode()).hexdigest(),
        "code": {
            p.name: _sha(p)
            for p in (
                Path(__file__),
                Path(__file__).with_name("multi_epoch_plan.py"),
                Path(__file__).with_name("train_lora_cuda.py"),
            )
        },
        "checkpoint_attempts": boundaries,
        "model": repr(model),
        # Optimizer state uses positional integer IDs, not parameter names.
        # Sorting the tensor-identity dict alone cannot bind moments to names.
        "optimizer_parameter_names": list(trained),
        "tensors": {
            n: [list(p.shape), str(p.dtype), str(p.device)]
            for n, p in model.named_parameters()
        },
        "fixed": {n: _tensor_sha(p) for n, p in fixed.items()},
        "torch": str(torch.__version__),
        "threads": torch.get_num_threads(),
        "device": str(device),
        "dtype": str(dtype),
        "scaler_class": type(scaler).__module__ + "." + type(scaler).__qualname__,
        "scaler_initial": scaler.state_dict(),
        "optimizer": optimizer.defaults,
    }
    identity = json.loads(_json(identity))
    output = Path(output)
    with locked(output):
        if not resume:
            output.mkdir(exist_ok=False, parents=True)
            (output / "run.json").write_text(_json(identity) + "\n")
            cursor, rows = initial_cursor(plan), []
        else:
            if Path(resume).resolve().parent != output.resolve():
                raise ValueError("Resume must belong to this run directory")
            if json.loads((output / "run.json").read_text()) != identity:
                raise ValueError("Run identity changed")
            cursor, rows = _restore(
                Path(resume),
                identity=identity,
                plan=plan,
                model=model,
                optimizer=optimizer,
                scaler=scaler,
                journal=output / "journal.jsonl",
            )
        if stop_after is not None and stop_after < cursor.attempted_updates:
            raise ValueError("Stop boundary precedes restored cursor")
        model.train()
        if not resume and 0 in boundaries:
            _publish(
                output / "attempt-000000",
                identity=identity,
                plan=plan,
                cursor=cursor,
                rows=rows,
                model=model,
                optimizer=optimizer,
                scaler=scaler,
            )
        try:
            while (group := next_group(plan, cursor)) is not None:
                if stop_after == cursor.attempted_updates:
                    break
                for param_group in optimizer.param_groups:
                    param_group["lr"] = group.learning_rate
                optimizer.zero_grad(set_to_none=True)
                group_tokens = sum(target_counts[i] for i in group.indices)
                for index in group.indices:
                    tokens, offset = examples[index]
                    context = (
                        torch.autocast(device.type, dtype=dtype)
                        if dtype is not None
                        else nullcontext()
                    )
                    with context:
                        loss, count = completion_loss(
                            model, torch.tensor(tokens, device=device), offset
                        )
                    if type(count) is not int or count != target_counts[index]:
                        raise ValueError("Completion target count differs from example")
                    objective = (
                        loss / len(group.indices)
                        if loss_reduction == "sequence_mean"
                        else loss * count / group_tokens
                    )
                    scaler.scale(objective).backward()
                if any(p.grad is None for p in trained.values()):
                    raise ValueError("Missing trainable gradient")
                before = scaler.get_scale()
                scaler.step(optimizer)
                scaler.update()
                applied = scaler.get_scale() >= before
                if any(
                    p._version != versions[n] or p.grad is not None
                    for n, p in fixed.items()
                ):
                    raise ValueError("Frozen tensor/buffer changed")
                if any(not torch.isfinite(p).all() for p in trained.values()):
                    raise ValueError("Nonfinite trained tensor")
                row = _row(plan, cursor, applied)
                cursor = advance(plan, cursor, optimizer_applied=applied)
                rows.append(row)
                # Publish first: a crash before journal append can recover exactly
                # one record from the immutable, hash-verified checkpoint.
                if cursor.attempted_updates in boundaries:
                    _publish(
                        output / f"attempt-{cursor.attempted_updates:06d}",
                        identity=identity,
                        plan=plan,
                        cursor=cursor,
                        rows=rows,
                        model=model,
                        optimizer=optimizer,
                        scaler=scaler,
                    )
                _append(output / "journal.jsonl", row)
        finally:
            model.zero_grad(set_to_none=True)
        return {
            "cursor": cursor.to_dict(),
            "journal": rows,
            "finished": next_group(plan, cursor) is None,
        }
