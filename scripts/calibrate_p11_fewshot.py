"""Freeze the BM25 empty-exception cutoff on original-train heldout only."""

import argparse
import hashlib
import json
from pathlib import Path

from diagnose_v10 import selected
from l10_dynamic_fewshot import DynamicBank
from p11_fewshot_policy import choose_threshold, query_terms

from lifemate.data import make_input
from lifemate.run_io import atomic_json


def calibrate(root, bank_directory, output):
    output = Path(output)
    policy_path = output.with_suffix(".policy.json")
    if output.exists() or policy_path.exists():
        raise FileExistsError("Preserve previous calibration")
    rows = selected(Path(root), "train-heldout")
    bank = DynamicBank(bank_directory)
    ids = {row["id"] for row in rows}
    if ids & {row["id"] for row in bank.examples}:
        raise ValueError("Heldout overlaps few-shot examples")
    observations = []
    for row in rows:
        item = make_input(row, "train")
        allowed = {
            name
            for app in item["context"]["installed_apps"].values()
            for name in app["tools"]
        }
        candidates = bank.candidates(item, allowed, row["id"])
        nearest = candidates[0] if candidates else None
        observations.append(
            {
                "id": row["id"],
                "nearest_empty": nearest is not None and not nearest["actual_calls"],
                "score": bank.score(query_terms(item), nearest) if nearest else 0.0,
                "gold_empty": not row["label"]["tool_calls"],
            }
        )
    manifest = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    result = {
        "partition": "train-heldout",
        "samples": len(rows),
        "holdout_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "excluded_source_ids": sorted(ids),
        "bank_pin": bank.pin,
        "minimum_support": 5,
        "minimum_precision": 0.9,
        "selection_rule": "max supported count, then precision, then cutoff; otherwise disable exception",
        "selected": choose_threshold(observations),
        "gold_empty": sum(x["gold_empty"] for x in observations),
        "nearest_empty": sum(x["nearest_empty"] for x in observations),
        "observations": observations,
        "no_dev_or_public": True,
    }
    atomic_json(output, result)
    # Only this allowlisted, label-free record may enter an inference package.
    atomic_json(
        policy_path,
        {
            k: result[k]
            for k in (
                "partition",
                "excluded_source_ids",
                "bank_pin",
                "minimum_support",
                "minimum_precision",
                "selected",
            )
        },
    )
    return {
        k: result[k] for k in ("samples", "selected", "gold_empty", "nearest_empty")
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True)
    p.add_argument("--bank", default="outputs/e5-fewshot-bank-v4-02")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    print(json.dumps(calibrate(args.root, args.bank, args.output)))


if __name__ == "__main__":
    main()
