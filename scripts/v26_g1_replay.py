"""Pin F4's original replay mix before adding D's G1 date-table format."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from v20_train_core import render_trajectory
from v22_data import validate_sources
from v22_training import epoch_rows, fingerprint
from v26_g1_errors import sha
from v26_g1_seeds import content_hash, write_rows

from lifemate.run_io import atomic_json


def checked_pool(messages_path, training_path, expected_pin, tokenizer):
    """Bind message bytes to the token and loss-mask bytes F4 actually used."""
    if sha(training_path) != expected_pin:
        raise ValueError("Replay pool differs from the exact parent training input")
    rows, tokens = [], 0
    with Path(messages_path).open() as messages, Path(training_path).open() as training:
        for line, target_line in zip(messages, training, strict=True):
            row, target = json.loads(line), json.loads(target_line)
            validate_sources([row], [], final_all_data=True)
            for key in ("id", "parent_id", "kind", "function_masked"):
                if row[key] != target[key]:
                    raise ValueError("Replay message and token identities differ")
            rendered = render_trajectory(row["messages"], row["tools"], tokenizer)
            for key in ("input_ids", "labels", "spans"):
                if rendered[key] != target[key]:
                    raise ValueError(
                        "Replay messages do not reproduce parent tokens/masks"
                    )
            tokens += len(target["input_ids"])
            rows.append(row)
    return rows, tokens


def prepare(plan_path, checkpoint_path, pool_root, tokenizer_path, output):
    from transformers import AutoTokenizer

    plan_path, checkpoint_path, pool_root, tokenizer_path, output = map(
        Path, (plan_path, checkpoint_path, pool_root, tokenizer_path, output)
    )
    if output.exists():
        raise ValueError("Preserve existing replay receipts; use a new directory")
    plan = json.loads(plan_path.read_text())
    config = plan["config"]
    checkpoint = json.loads(checkpoint_path.read_text())
    if config["arm_name"] != "F4" or checkpoint["state"]["sources_seen"] != 6188:
        raise ValueError("G1 replay requires the specified F4-final c6188 parent")
    if checkpoint["state"]["fingerprint"] != fingerprint(
        config["arm"], config["pool_pins"]
    ):
        raise ValueError("Parent checkpoint does not bind this replay configuration")
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    import hashlib

    if (
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        != plan["template_sha256"]
    ):
        raise ValueError("Parent tokenizer chat template changed")
    pools, receipts = {}, {}
    for name in config["arm"]["datasets"]:
        messages_path = pool_root / name / "messages.jsonl"
        training_path = pool_root / name / "training.jsonl"
        rows, tokens = checked_pool(
            messages_path, training_path, config["pool_pins"][name], tokenizer
        )
        pools[name] = rows
        receipts[name] = {
            "messages_sha256": sha(messages_path),
            "training_sha256": sha(training_path),
            "rows": len(rows),
            "tokens": tokens,
            "messages_reproduce_all_parent_tokens_and_masks": True,
        }
        print(json.dumps({"pool": name, "verified_rows": len(rows)}), flush=True)
    selected = epoch_rows(config["arm"], pools, 0, set())
    output.mkdir(parents=True)
    write_rows(output / "F4-replay-messages.jsonl", selected)
    report = {
        "status": "EXACT_REPLAY_PINNED_WAIT_D_DATE_TABLE",
        "training_ready": False,
        "parent": "F4-final-c6188-alpha1",
        "parent_plan_sha256": sha(plan_path),
        "parent_checkpoint_receipt_sha256": sha(checkpoint_path),
        "parent_fingerprint": checkpoint["state"]["fingerprint"],
        "recipe": config["arm"],
        "selection_epoch": 0,
        "rows": len(selected),
        "by_pool": dict(Counter(row["dataset"] for row in selected)),
        "selected_ids_sha256": content_hash(
            [(r["dataset"], r["id"]) for r in selected]
        ),
        "pools": receipts,
        "template_sha256": plan["template_sha256"],
        "files_sha256": {
            "F4-replay-messages.jsonl": sha(output / "F4-replay-messages.jsonl")
        },
        "remaining": [
            "Verify original ToolEnv execution provenance for replayed program/augmented rows",
            "Apply D date_table to every row and render again with assistant-only masks",
            "Combine arm shares, publish final hashes and obtain C GO before launch",
        ],
        "public_or_private_test_inputs": 0,
    }
    atomic_json(output / "replay-report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "checkpoint", "pool-root", "tokenizer", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    report = prepare(
        args.plan, args.checkpoint, args.pool_root, args.tokenizer, args.output
    )
    print(json.dumps({"status": report["status"], "rows": report["rows"]}))


if __name__ == "__main__":
    main()
