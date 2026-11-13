"""Measure a paired ASR change on the fixed A152 task panel and score it locally."""

import argparse
import json
import math
from pathlib import Path

from submission_entrypoint import runtime_config
from submission_runtime import CudaSubmissionSample, HardWatchdog, run_guarded_samples
from v20_g1_evaluate import (
    G1AudioSample,
    attach_adapter,
    evaluation_rows,
    sha,
    verify_fit_checkpoint,
)
from v22_release_asr import BatchedASR, sample_audio_paths

from lifemate.run_io import RunStore, atomic_json


class PairedASRSample(G1AudioSample):
    """Keep the selected I10 LLM/controller fixed and batch ASR in both arms."""

    def __init__(self, settings):
        CudaSubmissionSample.__init__(self, settings)
        attach_adapter(self, settings)
        self.asr = BatchedASR(settings["asr_model"], settings["asr_kind"])
        self.asr_count = sum(p.numel() for p in self.asr.model.parameters())
        if self.tensor_count + self.asr_count >= 6_000_000_000:
            raise ValueError("Combined real inference parameters must be below 6B")
        self.reset_memory_peak = self.backend.start_sample
        self.backend.start_sample = lambda: None

    def __call__(self, row, publish):
        self.asr.begin_sample(sample_audio_paths(row, self.root, self.split))
        return super().__call__(row, publish)


def conservative_count(model):
    from count_model_tensors import read_headers

    tensors, _ = read_headers(Path(model))
    return sum(math.prod(row["shape"]) for row in tensors.values())


def evaluate(bundle, training, base, spec_path, asr_model, asr_kind, asr_name, output):
    from v21_offline_guard import install

    install()
    bundle, training, base, spec_path, asr_model, output = map(
        Path, (bundle, training, base, spec_path, asr_model, output)
    )
    if output.exists():
        raise ValueError("Never repeat a paired measurement")
    spec = json.loads(spec_path.read_text())
    verify_fit_checkpoint(training, base, spec)
    rows, manifest = evaluation_rows(bundle, "audio", spec)
    config = runtime_config(
        {**spec["controller"], "timeout": 50}, measurement_budget=True
    )
    for flag in (
        "asr_context_from_env",
        "asr_current_beam_search",
        "asr_current_auto_language",
    ):
        if config.get(flag):
            raise ValueError("Paired ASR requires the same greedy batched decoding")
    settings = {
        "root": str(bundle / "data"),
        "split": "train",
        "model": str(base),
        "training": str(training),
        "fit_spec": spec,
        "config": config,
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "asr_model": str(asr_model),
        "asr_kind": asr_kind,
    }
    # Explicitly count the duplicated untied Qwen3 output head as in B3.
    llm = conservative_count(base)
    llm = max(llm, 4_411_424_256)
    counts = {"llm": llm, "asr": conservative_count(asr_model)}
    if llm >= 5_000_000_000 or sum(counts.values()) >= 6_000_000_000:
        raise ValueError("Conservative parameter total exceeds the rule")
    metadata = {
        "status": "running",
        "panel": "A152",
        "samples": len(rows),
        "spec_sha256": sha(spec_path),
        "bundle_sha256": sha(bundle / "manifest.json"),
        "asr_name": asr_name,
        "asr_kind": asr_kind,
        "parameters_conservative": counts,
        "watchdog_seconds": 50,
        "batch_all_sample_clips": True,
    }
    watchdog = HardWatchdog(
        PairedASRSample, settings, seconds=50, startup=1200, measurement_budget=True
    )
    with RunStore(output, metadata, [r["id"] for r in rows], resume=False) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


def verdict(candidate, control, metadata, control_metadata, traces):
    from v22_measurement import at_budget

    if (
        not candidate["complete"]
        or not control["complete"]
        or len(candidate["details"]) != 152
        or [r["id"] for r in candidate["details"]]
        != [r["id"] for r in control["details"]]
        or [r["id"] for r in traces] != [r["id"] for r in candidate["details"]]
    ):
        raise ValueError("Require complete paired A152 outcomes")
    for key in (
        "spec_sha256",
        "bundle_sha256",
        "watchdog_seconds",
        "batch_all_sample_clips",
    ):
        if metadata[key] != control_metadata[key]:
            raise ValueError("Paired LLM, panel or inference settings differ")
    if metadata["watchdog_seconds"] != 50 or not metadata["batch_all_sample_clips"]:
        raise ValueError("B3 requires 50-second measurements with batched ASR")
    seconds = [r.get("asr_seconds") for r in traces]
    if any(
        not isinstance(s, (int, float)) or not math.isfinite(s) or s < 0
        for s in seconds
    ):
        raise ValueError("Require observed ASR duration for every sample")
    counts = metadata["parameters_conservative"]
    if set(counts) != {"llm", "asr"} or any(
        type(v) is not int or v <= 0 for v in counts.values()
    ):
        raise ValueError("Require the conservative tensor counts")
    cand, ref = at_budget(candidate, 50), at_budget(control, 50)
    gain = cand["value"] - ref["value"]
    mean_seconds = sum(seconds) / len(seconds)
    return {
        "candidate": metadata["asr_name"],
        "control": control_metadata["asr_name"],
        "a152_at_50": cand,
        "control_at_50": ref,
        "a152_at_30": at_budget(candidate, 30),
        "control_at_30": at_budget(control, 30),
        "a152_gain": gain,
        "mean_asr_seconds_per_sample": mean_seconds,
        "parameters_conservative": counts,
        "promote": gain >= 2.0
        and sum(counts.values()) < 6_000_000_000
        and mean_seconds <= 5,
    }


def score_pair(root, candidate, control, output):
    from v20_score_g0 import collect_panel, rollout_metric

    from lifemate.data import load_runtime, read_jsonl, tools_from_catalog

    root, candidate, control, output = map(Path, (root, candidate, control, output))
    if output.exists():
        raise ValueError("Never replace a paired result")
    paths = {"candidate": candidate, "control": control}
    metadata = {
        arm: json.loads(p.with_suffix(".run.json").read_text())
        for arm, p in paths.items()
    }
    traces = read_jsonl(candidate.with_suffix(".traces.jsonl"))
    ids = [r["id"] for r in traces]
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    scored = {
        arm: rollout_metric(collect_panel([p], ids), ids, root, raw, catalog, runtime)
        for arm, p in paths.items()
    }
    result = verdict(
        scored["candidate"],
        scored["control"],
        metadata["candidate"],
        metadata["control"],
        traces,
    )
    atomic_json(output, {**result, "scores": scored})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    run = sub.add_parser("evaluate")
    for name in ("bundle", "training", "base", "spec", "asr-model", "output"):
        run.add_argument("--" + name, type=Path, required=True)
    run.add_argument("--asr-kind", choices=("qwen", "whisper"), required=True)
    run.add_argument("--asr-name", required=True)
    score = sub.add_parser("score")
    for name in ("root", "candidate", "control", "output"):
        score.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "evaluate":
        evaluate(
            args.bundle,
            args.training,
            args.base,
            args.spec,
            args.asr_model,
            args.asr_kind,
            args.asr_name,
            args.output,
        )
    else:
        print(
            json.dumps(score_pair(args.root, args.candidate, args.control, args.output))
        )


if __name__ == "__main__":
    main()
