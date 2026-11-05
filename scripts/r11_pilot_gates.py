"""CPU validation for the separately planned one-block R5 Mac pilot.

This module never loads a model or launches training. The failed LoRA16 gates
remain failed; only a complete independent one-block ladder can pass here.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from r11_mlx_backward_probe import lora_configuration, read_training_pair
from r11_probe_parity import load_probe
from r11_rationalize import digest
from render_fewshot_training import verify_paths


def verify_ladder(
    probes,
    model_identity,
    selection_paths,
    dataset_path,
    report_path,
    mode="frozen-prefix",
):
    if mode not in {"frozen-prefix", "materialized-prefix"}:
        raise ValueError("Unknown independent ladder forward strategy")
    if set(probes) != {"tiny32", "tiny128", "whole_min", "whole_max"} or set(
        selection_paths
    ) != {"whole_min", "whole_max"}:
        raise ValueError("Complete independent one-block probe ladder required")
    recipe_report = json.loads(Path(report_path).read_text())
    verify_paths(recipe_report["files_sha256"])
    if recipe_report["files_sha256"].get(str(dataset_path)) != digest(dataset_path):
        raise ValueError("Whole-prompt probes must match the current pilot data")
    reports, fingerprints, identity = {}, {}, None
    for stage in ("tiny32", "tiny128", "whole_min", "whole_max"):
        directory = Path(probes[stage])
        if directory.is_absolute():
            raise ValueError("Relative probe paths required")
        report, gradients, _ = load_probe(directory, mode)
        if mode == "materialized-prefix" and (
            report.get("forward_source_sha256")
            != digest("scripts/r11_materialized_prefix.py")
            or not 0
            <= report.get("matched_suffix_gradient_relative_l2", math.inf)
            <= 1e-3
            or not 0 <= report.get("matched_suffix_loss_relative", math.inf) <= 1e-3
        ):
            raise ValueError("Materialized-prefix suffix parity/source gate failed")
        if (
            report["layers"] != 1
            or report["frozen_prefix_eval_layers"] != 31
            or report["lora_config"] != lora_configuration(1)
            or report["model_identity"] != model_identity
            or report["seed"] != 2026
            or len(gradients) != 14
            or any(".layers.31." not in key for key in gradients)
            or report["source_sha256"] != digest("scripts/r11_mlx_backward_probe.py")
        ):
            raise ValueError("Probe is not the independently verified final block")
        common = {
            k: report[k]
            for k in (
                "model",
                "lora_config",
                "runtime_versions",
                "trainable_parameters",
            )
        }
        if identity is None:
            identity = common
        if identity != common:
            raise ValueError("Probe ladder model/runtime/capacity differs")
        if stage.startswith("tiny"):
            if report["whole_pair"] or report["tokens"] != int(stage[4:]):
                raise ValueError("Tiny ladder stage input differs")
        else:
            selection_path = Path(selection_paths[stage])
            selection, _, input_hashes = read_training_pair(selection_path)
            verify_paths(report["input_sha256"])
            if (
                not report["whole_pair"]
                or report["input"] != selection
                or report["input_sha256"] != input_hashes
                or selection["dataset"] != str(dataset_path)
                or selection["report"] != str(report_path)
                or report["tokens"] != selection["total_tokens"]
                or not 0 < report["completion_tokens"] < report["tokens"] <= 8072
                or (
                    stage == "whole_max"
                    and report["tokens"] != recipe_report["max_total_tokens"]
                )
            ):
                raise ValueError("Complete training-pair probe identity differs")
        reports[stage] = report
        fingerprints.update(
            {
                str(directory / n): digest(directory / n)
                for n in ("run.json", "gradients.npz")
            }
        )
    return reports, fingerprints


def verify_recipe(rows, report, allowed, excluded):
    """Check complete trajectories and source-family isolation before sampling."""
    if (
        not rows
        or len(rows) != report["pairs"]
        or len({r["id"] for r in rows}) != len(rows)
        or report["recipe"]["retrieval"] != "e5"
        or report["recipe"]["max_seq_length"] != 8072
    ):
        raise ValueError("Expected the complete frozen E5 pilot recipe")
    groups, prompts = defaultdict(list), defaultdict(set)
    for row in rows:
        demos = set(row["demonstration_sources"])
        if (
            row["source_id"] not in allowed
            or row["source_id"] in excluded
            or row["source_id"] in demos
            or demos & excluded
            or not demos <= allowed
            or row["prompt_tokens"] + row["completion_tokens"] != row["total_tokens"]
            or not 0 < row["completion_tokens"] < row["total_tokens"] <= 8072
        ):
            raise ValueError("Training row violates source/mask/context isolation")
        groups[row["trajectory_id"]].append(row)
        prompts[row["prompt"]].add(row["terminal"])
    for group in groups.values():
        ordered = sorted(group, key=lambda r: r["step"])
        if (
            [r["step"] for r in ordered] != list(range(len(ordered)))
            or [r["terminal"] for r in ordered] != [False] * (len(ordered) - 1) + [True]
            or len({r["source_id"] for r in ordered}) != 1
        ):
            raise ValueError("Pilot cannot train a partial or mixed-source trajectory")
    empty = sum(len(group) == 1 for group in groups.values())
    if (
        any(len(values) != 1 for values in prompts.values())
        or report["terminal_continuation_conflicts"] != 0
        or len(groups) != report["trajectories"]
        or empty != report["no_call_trajectories"]
        or max(r["total_tokens"] for r in rows) != report["max_total_tokens"]
        or abs(empty / len(groups) - report["recipe"]["training_empty_source_fraction"])
        > 1 / len(groups)
    ):
        raise ValueError(
            "Recipe conflicts or empty prevalence differ from frozen audit"
        )
    return {"pairs": len(rows), "trajectories": len(groups), "empty": empty}


def pilot_budget(config, prior_supervisors):
    """A small fixed pilot cannot extend its one-hour budget through failed retries."""
    updates, accumulation = config["updates"], config["accumulation"]
    steps = config["checkpoint_steps"]
    if (
        type(updates) is not int
        or type(accumulation) is not int
        or min(updates, accumulation) < 1
        or updates * accumulation > 128
        or not steps
        or any(type(step) is not int for step in steps)
        or steps != sorted(set(steps))
        or steps[0] < 1
        or steps[-1] != updates
        or config.get("seed") != 2026
        or not math.isfinite(config["peak_lr"])
        or not 0 < config["peak_lr"] <= 1e-4
        or not 0 < config["wall_seconds"] <= 3500
    ):
        raise ValueError("Invalid bounded pilot update/checkpoint/time plan")
    elapsed, jobs = 0.0, set()
    for record in prior_supervisors:
        if (
            record.get("session") != "R"
            or record.get("status") not in {"complete", "failed", "released"}
            or record["job"] in jobs
        ):
            raise ValueError("Every prior pilot attempt must be terminal and unique")
        jobs.add(record["job"])
        start = datetime.fromisoformat(record["started_at"])
        end = datetime.fromisoformat(record["finished_at"])
        duration = (end - start).total_seconds()
        if start.tzinfo is None or end.tzinfo is None or duration < 0:
            raise ValueError("Invalid prior pilot wall-time record")
        elapsed += duration
    if elapsed + config["wall_seconds"] > 3500:
        raise ValueError("Prior pilot attempts exhaust the shared one-hour budget")
    return {"previous_seconds": elapsed, "planned_seconds": config["wall_seconds"]}
