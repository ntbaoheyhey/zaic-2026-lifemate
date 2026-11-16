"""CPU-reviewed observer for a separately approved training execution.

No model loader, data reader, upload or launch entry point is provided. The
accepted core and its arithmetic remain unchanged. Failed runs cannot resume.
"""

from __future__ import annotations

import math
from pathlib import Path
from unittest.mock import patch

from autopilot_state import atomic_write
from v13_cuda_readiness import frozen_fingerprint, tensor_sha


def train_strict(
    model, examples, plan, *, output, provenance, loss_reduction, device, dtype
):
    """Observe the exact core, checkpointing only initialization and completion.

    An aborting attempt is counted separately from the completed core journal.
    In particular, a skipped optimizer step can abort before the core advances
    its cursor. Neither that run nor an arbitrary interrupted run is resumable.
    """
    import multi_epoch_cuda as core
    import torch

    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    trained = {n: p for n, p in model.named_parameters() if p.requires_grad}
    if not trained:
        raise ValueError("Trainable parameters required")
    before = {n: tensor_sha(p) for n, p in trained.items()}
    frozen = frozen_fingerprint(model)
    audit = {
        "version": 1,
        "plan_sha256": plan.sha256,
        "loss_reduction": loss_reduction,
        "checkpoint_attempts": [0, plan.total_groups],
        "resume_allowed": False,
        "attempted": 0,
        "applied": 0,
        "skipped": 0,
        "failed_attempt": None,
        "completed_groups": [],
        "active_group": None,
        "valid": False,
    }
    raw_loss = core.completion_loss

    def observed_loss(*args):
        if audit["active_group"] is None:
            audit["attempted"] += 1
            audit["active_group"] = {
                "attempt": audit["attempted"],
                "losses": [],
                "optimizer_applied": False,
            }
        loss, count = raw_loss(*args)
        value = float(loss.detach())
        audit["active_group"]["losses"].append(
            {"loss": value if math.isfinite(value) else None, "targets": count}
        )
        if not math.isfinite(value):
            raise ValueError("Nonfinite completion loss before optimizer mutation")
        return loss, count

    class StrictScaler(torch.amp.GradScaler):
        def step(self, optimizer, *args, **kwargs):
            self.unscale_(optimizer)
            gradients = [p.grad for p in trained.values()]
            finite = sum(
                g is not None and bool(torch.isfinite(g).all()) for g in gradients
            )
            audit["active_group"]["gradient_tensors"] = len(gradients)
            audit["active_group"]["finite_gradient_tensors"] = finite
            if finite != len(gradients):
                raise ValueError(
                    "Missing or nonfinite gradient before optimizer mutation"
                )
            # Zero gradients and LR=0 can be valid; do not demand tensor changes.
            return super().step(optimizer, *args, **kwargs)

        def update(self, new_scale=None):
            before_scale = self.get_scale()
            super().update(new_scale)
            group = audit["active_group"]
            group.update(scale_before=before_scale, scale_after=self.get_scale())
            if self.get_scale() < before_scale:
                audit["skipped"] += 1
                raise ValueError("AMP skipped an optimizer step; progression aborted")
            group["optimizer_applied"] = True
            audit["applied"] += 1
            audit["completed_groups"].append(group)
            audit["active_group"] = None

    scaler = StrictScaler(torch.device(device).type, init_scale=128)
    try:
        with patch.object(core, "completion_loss", observed_loss):
            result = core.train_epochs(
                model,
                examples,
                plan,
                output=output,
                checkpoint_attempts=audit["checkpoint_attempts"],
                provenance=provenance,
                loss_reduction=loss_reduction,
                device=device,
                dtype=dtype,
                scaler=scaler,
            )
        if (
            not result["finished"]
            or audit["applied"] != plan.total_groups
            or audit["skipped"]
            or audit["active_group"] is not None
        ):
            raise ValueError("Incomplete strict training run")
        audit["valid"] = True
    except Exception as exc:
        audit["failed_attempt"] = audit["active_group"]
        audit["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        audit["frozen_unchanged"] = frozen_fingerprint(model) == frozen
        audit["changed_trainable_tensors"] = sum(
            tensor_sha(p) != before[n] for n, p in trained.items()
        )
        journal = output / "journal.jsonl"
        audit["core_journal_completed"] = (
            len(journal.read_text().splitlines()) if journal.exists() else 0
        )
        if not audit["frozen_unchanged"]:
            audit["valid"] = False
            audit["frozen_error"] = "Frozen tensor or quantization metadata changed"
        output.mkdir(parents=True, exist_ok=True)
        atomic_write(output / "strict-audit.json", audit)
    if not audit["valid"]:
        raise ValueError("Frozen tensor or quantization metadata changed")
    return {"core": result, "audit": audit}
