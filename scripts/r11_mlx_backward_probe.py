"""Small R7 runtime probe; never save a trained adapter or claim quality gain."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from importlib.metadata import version
from pathlib import Path

from completion_dataset import RawCompletionDataset
from completion_loss import exclusive_end_loss
from r11_rationalize import verify_model

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def has_parameter_leaves(parameters):
    """MLX preserves empty nested modules even when all their arrays are frozen."""
    if isinstance(parameters, dict):
        return any(has_parameter_leaves(value) for value in parameters.values())
    if isinstance(parameters, (list, tuple)):
        return any(has_parameter_leaves(value) for value in parameters)
    return True


def configure_training_mode(model, frozen_prefix):
    model.train()
    evaluated = 0
    if frozen_prefix:
        for layer in model.layers:
            if has_parameter_leaves(layer.trainable_parameters()):
                break
            layer.eval()
            evaluated += 1
    return evaluated


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_training_pair(selection_path):
    """Pin a complete training pair for either the easiest or stress probe."""
    selection = json.loads(selection_path.read_text())
    data = Path(selection["dataset"])
    report_path = Path(
        selection.get("report", "outputs/v11-r5-render-r4-e5-01/report.json")
    )
    if data.is_absolute() or report_path.is_absolute():
        raise ValueError("Training probe paths must be relative")
    report = json.loads(report_path.read_text())
    if report["files_sha256"].get(str(data)) != digest(data):
        raise ValueError("Training pair fingerprint changed")
    selected = [r for r in read_jsonl(data) if r["id"] == selection["id"]]
    if len(selected) != 1:
        raise ValueError("Training pair selection must identify exactly one row")
    row = selected[0]
    if (
        row["source_id"] != selection["source_id"]
        or row["total_tokens"] != selection["total_tokens"]
        or not 0 < row["completion_tokens"] < row["total_tokens"] <= 8072
    ):
        raise ValueError("Training pair identity or full length changed")
    return (
        selection,
        row,
        {str(p): digest(p) for p in (selection_path, data, report_path)},
    )


def audit_update(before, after, trainable_names):
    """MLX arrays are immutable under optimizer.update; frozen objects must stay."""
    import numpy as np

    if before.keys() != after.keys() or not set(trainable_names) <= before.keys():
        raise ValueError("Optimizer changed the parameter inventory")
    frozen_changed = [
        name
        for name in before
        if name not in trainable_names and before[name] is not after[name]
    ]
    changed = [
        name
        for name in trainable_names
        if not np.array_equal(np.array(before[name]), np.array(after[name]))
    ]
    finite = all(np.isfinite(np.array(after[name])).all() for name in trainable_names)
    return {
        "changed_adapter_tensors": len(changed),
        "changed_frozen_tensors": frozen_changed,
        "finite_updated_adapters": finite,
        "adapter_only_update": bool(changed) and not frozen_changed and finite,
    }


def lora_configuration(layers):
    return {
        "fine_tune_type": "lora",
        "num_layers": layers,
        "lora_parameters": {
            "rank": 4,
            "scale": 1.0,
            "dropout": 0.0,
            "keys": [
                "self_attn.q_proj",
                "self_attn.k_proj",
                "self_attn.v_proj",
                "self_attn.o_proj",
                "linear_attn.in_proj_qkv",
                "linear_attn.in_proj_z",
                "linear_attn.in_proj_a",
                "linear_attn.in_proj_b",
                "linear_attn.out_proj",
                "mlp.gate_proj",
                "mlp.up_proj",
                "mlp.down_proj",
            ],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="models/v10-d-main-4bit")
    parser.add_argument("--layers", type=int, choices=[1, 4, 16], default=16)
    parser.add_argument(
        "--mode",
        choices=["blanket", "frozen-prefix", "materialized-prefix"],
        required=True,
    )
    parser.add_argument("--tokens", type=int, default=128)
    parser.add_argument("--whole-training-pair", action="store_true")
    parser.add_argument(
        "--training-pair-selection",
        type=Path,
        default=Path("outputs/v11-r5-feasibility-input-01.json"),
    )
    args = parser.parse_args()
    owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
    if owner.get("session") != "R" or owner.get("job") != args.job:
        raise ValueError("R must own the shared Mac slot")
    if (
        args.output.exists()
        or args.output.is_absolute()
        or Path(args.model).is_absolute()
        or not 4 <= args.tokens <= 512
        or (args.mode == "materialized-prefix" and args.layers != 1)
    ):
        raise ValueError("Fresh relative output and synthetic length4..512 required")
    args.output.mkdir(parents=True)
    record = {
        "started_at": timestamp(),
        "status": "running",
        "mode": args.mode,
        "layers": args.layers,
        "whole_pair": args.whole_training_pair,
        "source_sha256": digest(__file__),
        "quality_claim": False,
        "updates": 0,
        "model": args.model,
        "seed": 2026,
        "lora_config": lora_configuration(args.layers),
    }
    atomic_json(args.output / "run.json", record)
    started = time.monotonic()
    try:
        record["model_identity"] = verify_model(Path(args.model))
        record["runtime_versions"] = {
            package: version(package)
            for package in ("mlx", "mlx-lm", "numpy", "transformers")
        }
        import mlx.core as mx
        import numpy as np
        from mlx import nn, optimizers
        from mlx.utils import tree_flatten
        from mlx_lm import load
        from mlx_lm.tuner.utils import linear_to_lora_layers

        model, tokenizer = load(args.model, lazy=False, trust_remote_code=False)
        model.freeze()
        mx.random.seed(record["seed"])
        linear_to_lora_layers(
            model,
            args.layers,
            record["lora_config"]["lora_parameters"],
        )
        params = tree_flatten(model.trainable_parameters())
        if not params or any(not n.endswith((".lora_a", ".lora_b")) for n, _ in params):
            raise ValueError("Only adapters may be trainable")
        mx.eval(model.parameters())
        if args.whole_training_pair:
            selection, row, input_hashes = read_training_pair(
                args.training_pair_selection
            )
            dataset = RawCompletionDataset(
                [row], tokenizer, [selection["source_id"]], 8072
            )
            tokens, offset = dataset.process(row)
            record["input"] = selection
            record["input_sha256"] = input_hashes
        else:
            base = tokenizer.encode(
                "Hãy bật đèn phòng khách và báo lại kết quả. ", add_special_tokens=False
            )
            tokens = (base * (args.tokens // len(base) + 1))[: args.tokens]
            offset = len(tokens) // 2
            record["input"] = "synthetic Vietnamese runtime probe, not SFT data"
        batch = mx.array([tokens])
        lengths = mx.array([[offset, len(tokens)]])
        record["input_token_sha256"] = hashlib.sha256(
            json.dumps([tokens, offset]).encode()
        ).hexdigest()
        model.eval()
        reference, _ = exclusive_end_loss(model, batch, lengths)
        mx.eval(reference)
        reference = reference.item()
        record["frozen_prefix_eval_layers"] = configure_training_mode(
            model, args.mode != "blanket"
        )
        prefix = None
        if args.mode == "materialized-prefix":
            from r11_materialized_prefix import MaterializedPrefixLoss

            prefix = MaterializedPrefixLoss(model)
            prefix.prepare(batch)
            record["forward_source_sha256"] = digest(
                "scripts/r11_materialized_prefix.py"
            )
        record.update(
            tokens=len(tokens),
            completion_tokens=len(tokens) - offset,
            trainable_parameters=sum(p.size for _, p in params),
            reference_loss=reference,
        )
        atomic_json(args.output / "run.json", record)
        begin = time.monotonic()
        (loss, count), gradients = nn.value_and_grad(
            model, prefix.loss if prefix else exclusive_end_loss
        )(model, batch, lengths)
        mx.eval(loss, count, gradients)
        if prefix:
            # Same precomputed prefix and exact capacity; this paired comparison
            # does not reuse the failed whole-autodiff gradient as a reference.
            model.eval()
            (eval_loss, _), eval_gradients = nn.value_and_grad(model, prefix.loss)(
                model, batch, lengths
            )
            mx.eval(eval_loss, eval_gradients)
            a, b = dict(tree_flatten(gradients)), dict(tree_flatten(eval_gradients))
            delta = math.sqrt(
                sum(
                    float(
                        np.square(
                            np.array(a[k], dtype=np.float64)
                            - np.array(b[k], dtype=np.float64)
                        ).sum()
                    )
                    for k in a
                )
            )
            norm = math.sqrt(
                sum(float(np.square(np.array(b[k], dtype=np.float64)).sum()) for k in b)
            )
            record["matched_suffix_gradient_relative_l2"] = delta / max(norm, 1e-12)
            record["matched_suffix_loss_relative"] = abs(
                loss.item() - eval_loss.item()
            ) / max(abs(eval_loss.item()), 1e-12)
            configure_training_mode(model, True)
        flat = tree_flatten(gradients)
        values = {name: np.array(value.astype(mx.float32)) for name, value in flat}
        finite = all(np.isfinite(value).all() for value in values.values())
        norm = math.sqrt(
            sum(
                float(np.square(value.astype(np.float64)).sum())
                for value in values.values()
            )
        )
        np.savez(args.output / "gradients.npz", **values)
        relative = abs(loss.item() - reference) / max(abs(reference), 1e-12)
        before = dict(tree_flatten(model.parameters()))
        optimizer = optimizers.SGD(learning_rate=1e-4)
        optimizer.update(model, gradients)
        mx.eval(model.trainable_parameters(), optimizer.state)
        update_audit = audit_update(
            before, dict(tree_flatten(model.parameters())), dict(params)
        )
        record.update(
            status="complete",
            loss=loss.item(),
            relative_loss_difference=relative,
            finite_gradients=finite,
            gradient_l2=norm,
            backward_seconds=time.monotonic() - begin,
            gate_pass=finite
            and norm > 0
            and relative <= 1e-3
            and record.get("matched_suffix_gradient_relative_l2", 0) <= 1e-3
            and record.get("matched_suffix_loss_relative", 0) <= 1e-3
            and update_audit["adapter_only_update"],
            updates=1,
            update_audit=update_audit,
            gradients_sha256=digest(args.output / "gradients.npz"),
        )
    except BaseException as error:
        record.update(
            status="failed", error_type=type(error).__name__, error=str(error)
        )
        raise
    finally:
        record.update(
            finished_at=timestamp(), elapsed_seconds=time.monotonic() - started
        )
        atomic_json(args.output / "run.json", record)
    print(json.dumps(record, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
