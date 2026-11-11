"""Re-evaluate the retained F1 checkpoint using the passed I10 transform."""

import argparse
import json
from pathlib import Path

from v20_g0_cuda import evaluate


def run(bundle, base, adapter, output):
    config = json.loads((bundle / "config.json").read_text())
    if not (
        config.get("initiative") == "F1-I10"
        and config.get("inference_transform") == "untied-merge-cache-i10"
        and config.get("evaluation_only") is True
        and len(set(config["source_ids"])) == 100
        and not set(config["source_ids"]) & set(config["excluded_ancestry"])
    ):
        raise ValueError("Require the clean, retained F1 evaluation contract")
    evaluate(
        bundle,
        base,
        adapter,
        output,
        0,
        panels=["teacher-forced", "train100", "h50"],
        num_shards=1,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.bundle, args.base, args.adapter, args.output)


if __name__ == "__main__":
    main()
