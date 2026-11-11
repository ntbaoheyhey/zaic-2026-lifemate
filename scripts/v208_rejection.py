"""Generate bounded train-only sampled rollouts; all acceptance stays local."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from submission_runtime import HardWatchdog
from v208_cache_probe import MergedCachedProbeSample

from lifemate.data import read_jsonl
from lifemate.run_io import RunStore, atomic_json

SAMPLING = {"do_sample": True, "temperature": 0.7, "top_p": 0.9, "top_k": 0}


class SamplingModel:
    """Scope stochastic decoding to this training-data generation worker."""

    def __init__(self, model):
        self._model = model

    def __getattr__(self, name):
        return getattr(self._model, name)

    def __call__(self, *args, **kwargs):
        return self._model(*args, **kwargs)

    def generate(self, *args, **kwargs):
        kwargs.update(SAMPLING)
        return self._model.generate(*args, **kwargs)


def trial_seed(source, trial):
    if type(trial) is not int or not 1 <= trial <= 4:
        raise ValueError("Require one of the four registered trials")
    raw = f"v208-i12:{source}:{trial}".encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:4], "big") % (2**31)


class SampledTrainSample(MergedCachedProbeSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.backend.model = SamplingModel(self.backend.model)

    def __call__(self, row, publish):
        import random

        import torch

        row = dict(row)
        trial = row.pop("sampling_trial")
        seed = trial_seed(row["id"], trial)
        random.seed(seed)
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        # The parent creates a fresh original ToolEnv and clears prefix state.
        result = super().__call__(row, publish)
        result["trace"].update(sampling_trial=trial, sampling_seed=seed)
        return result


def validate_config(config, rows):
    ids = config.get("source_ids", [])
    if not (
        config.get("initiative") == "I12"
        and config.get("authorization") == "USER PRE-APPROVED v20.6"
        and config.get("training") is False
        and config.get("sampling") == SAMPLING
        and config.get("trials") == 4
        and len(ids) == len(set(ids)) == 100
        and [r["id"] for r in rows] == ids
        and not set(ids) & set(config["excluded_ancestry"])
        and not set(ids) & set(config["f1_source_ids"])
        and config.get("inference_transform") == "untied-merge-cache-i10"
    ):
        raise ValueError("Require the clean, fixed I12 train-only sampling plan")
    if any(set(r) != {"id", "context", "history", "audio_text"} for r in rows):
        raise ValueError("Training-data inference must receive visible fields only")
    controller = config["controller"]
    if not (
        controller["timeout"] == 30
        and controller["max_tokens"] == 256
        and controller["context_limit"] == 16384
        and controller["controller"] == "native"
        and controller["fewshot_token_budget"] == 0
    ):
        raise ValueError("Fixed I12 controller or watchdog changed")
    return ids


def run(bundle, base, adapter, output):
    config = json.loads((bundle / "config.json").read_text())
    rows = read_jsonl(bundle / "evaluation/data/train/train.jsonl")
    ids = validate_config(config, rows)
    evaluation = json.loads((bundle / "evaluation/config.json").read_text())
    if set(evaluation["initial_state_hashes"]) != set(ids):
        raise ValueError("Initial environment identities differ from the source panel")
    output.mkdir(parents=True, exist_ok=False)
    settings = {
        "root": str(bundle / "evaluation/data"),
        "split": "train",
        "model": str(base),
        "adapter": str(adapter),
        "config": config["controller"],
        "initial_state_hashes": evaluation["initial_state_hashes"],
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "merge": True,
        "startup_receipt": str(output / "startup.jsonl"),
    }
    watchdog = HardWatchdog(SampledTrainSample, settings, startup=600)
    try:
        watchdog.start()
        for trial in range(1, 5):
            with RunStore(
                output / f"trial-{trial}.jsonl",
                {"trial": trial, "sampling": SAMPLING, "status": "running"},
                ids,
                resume=False,
            ) as store:
                for index, row in enumerate(rows):
                    result = watchdog.run(
                        {**row, "sampling_trial": trial},
                        output / f"trial-{trial}-attempts" / f"{index:04d}",
                    )
                    result["trace"].update(
                        sampling_trial=trial, sampling_seed=trial_seed(row["id"], trial)
                    )
                    store.append(result["prediction"], result["trace"])
                store.update_metadata({"status": "complete"})
    finally:
        watchdog.close()
    result = {
        "status": "AWAIT_LOCAL_EXACT_REPLAY_AND_MANUAL_AUDIT",
        "sources": 100,
        "rollouts": 400,
        "training": False,
        "promotion": False,
    }
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "base", "adapter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.bundle, args.base, args.adapter, args.output)))


if __name__ == "__main__":
    main()
