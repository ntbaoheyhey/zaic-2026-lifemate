"""Prepare and validate public measurements under the v22 policy."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from submission_entrypoint import validate_predictions
from submission_format import public_inputs
from v208_prepare_public import prepare
from v208_public import V22_POLICY, fit_receipt, require_reference, sha
from v208_public_worker import ASR_METADATA_NAMES

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json


def reference(model_plan, spec_path, repo, output, asr_name, asr_kind, authorization="USER-APPROVED v22-A"):
    """Pin inference identity without requiring a dev score or a promotion."""
    repo, spec_path, output = map(Path, (repo, spec_path, output))
    if output.exists():
        raise ValueError("Never overwrite a public reference")
    plan = json.loads(Path(model_plan).read_text())
    spec = json.loads(spec_path.read_text())
    # Freeze this inference checkout. Training plans can also pin unrelated
    # historical helpers that are absent from the current worktree.
    names = {
        path.relative_to(repo).as_posix()
        for folder in ("scripts", "src")
        for path in (repo / folder).rglob("*.py")
    }
    names.update(
        "scripts/" + name
        for name in (
            "v208_public.py",
            "v208_public_worker.py",
            "v208_g1_eval_worker.py",
            "v20_score_g1.py",
            "v20_score_g0.py",
            "v2010_f1.py",
            "v2010_stable.py",
            "v2010_g3.py",
            "v2010_epoch.py",
            "v2010_g3_public.py",
            "v2010_i15.py",
            "v20_model_download.py",
            "v21_offline_guard.py",
            "v22_asr_task_eval.py",
            "v22_release_asr.py",
            "v22_asr_train.py",
            "v22_measurement.py",
        )
    )
    result = {
        "authorization": authorization,
        "measurement_policy": V22_POLICY,
        "training": False,
        "promotion": False,
        "model": plan["model"],
        "packages": plan["packages"],
        "template_sha256": plan["template_sha256"],
        "spec_sha256": sha(spec_path),
        "fit_receipt": fit_receipt(spec),
        "watchdog_seconds": 50,
        "batch_all_sample_clips": True,
        "asr_name": asr_name,
        "asr_kind": asr_kind,
        "source_sha256": {name: sha(repo / name) for name in sorted(names)},
    }
    require_reference(result, spec_path, repo)
    atomic_json(output, result)
    return result


def prepare_job(
    root,
    model_plan,
    spec,
    repo,
    asr_metadata,
    output,
    index,
    asr_name,
    asr_kind,
    cap=14400,
    authorization="USER-APPROVED v22-A",
):
    """Seal only code, model identity and one public input shard; no labels."""
    repo, output, asr_metadata = map(Path, (repo, output, asr_metadata))
    if output.exists():
        raise ValueError("Never overwrite a public job")
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        ref_path = stage / "reference.json"
        ref = reference(model_plan, spec, repo, ref_path, asr_name, asr_kind, authorization)
        for name in ref["source_sha256"]:
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((repo / name).read_bytes())
        pins = json.loads(Path(spec).read_text())["asr_sha256"]
        for name, pin in pins.items():
            if name in ASR_METADATA_NAMES:
                source = asr_metadata / name
                if sha(source) != pin:
                    raise ValueError("Selected ASR metadata differs from its spec")
                path = stage / "asr" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source.read_bytes())
        return prepare(root, ref_path, spec, stage, output, index, cap)


def assemble(root, shards, output):
    """Keep every executed call and offer every kit-valid 634-row result."""
    from make_submission import make_submission

    root, output = Path(root).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError("Never overwrite a public file")
    if len(shards) != 2:
        raise ValueError("Require both public shards")
    ids, _, _ = public_inputs(root)
    if len(ids) != 634:
        raise ValueError("Require the official 634 public samples")
    predictions, traces, evidence = [], [], []
    identity = None
    for index, shard in enumerate(map(Path, shards)):
        run = json.loads((shard / "public.run.json").read_text())
        if (
            run.get("status") != "complete"
            or run.get("samples") != 317
            or run.get("index") != index
            or run.get("count") != 2
            or run.get("measurement_policy") != V22_POLICY
            or run.get("watchdog_seconds") != 50
            or run.get("controller_seconds") != 50
            or run.get("batch_all_sample_clips") is not True
        ):
            raise ValueError("Require two complete v22 public measurements")
        current = {
            key: run[key]
            for key in (
                "reference_sha256",
                "spec_sha256",
                "source_sha256",
                "fit_receipt",
                "asr_name",
                "asr_kind",
            )
        }
        if identity is not None and current != identity:
            raise ValueError("Public shards used different checkpoints or ASR")
        identity = current
        rows = read_jsonl(shard / "public.jsonl")
        logs = read_jsonl(shard / "public.traces.jsonl")
        validate_predictions(rows, logs, ids[index * 317 : (index + 1) * 317])
        predictions.extend(rows)
        traces.extend(logs)
        evidence.append(
            {
                "predictions_sha256": sha(shard / "public.jsonl"),
                "traces_sha256": sha(shard / "public.traces.jsonl"),
            }
        )
    validate_predictions(predictions, traces, ids)
    with tempfile.TemporaryDirectory() as directory:
        merged = Path(directory) / "merged.jsonl"
        merged.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in predictions)
        )
        staged = Path(directory) / "submission.jsonl"
        made = make_submission(merged, staged, root)
        if made["status"] != "PASS" or made["do_nothing_fills"]:
            raise ValueError("Submission must preserve all measured predictions")
        validation = subprocess.run(
            [
                sys.executable,
                "-m",
                "zaic_tools",
                "--split",
                "public_test",
                "--root",
                str(root),
                "--validate",
                str(staged),
            ],
            cwd=root / "public_test",
            capture_output=True,
            text=True,
            check=False,
        )
        if validation.returncode:
            raise ValueError(
                "Kit validation failed: " + validation.stdout + validation.stderr
            )
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(staged.read_bytes())
    result = {
        "status": "READY_FOR_USER_UPLOAD",
        "samples": 634,
        "empty": sum(not row["tool_calls"] for row in predictions),
        "timeouts": sum(bool(row["timed_out"]) for row in traces),
        "watchdog": 50,
        "asr": identity["asr_name"],
        "asr_kind": identity["asr_kind"],
        "batch_all_sample_clips": True,
        "sha256": sha(output),
        "kit_validation_exit": validation.returncode,
        "source_evidence": evidence,
        "public_score": None,
    }
    output.with_suffix(".kit.log").write_text(validation.stdout + validation.stderr)
    atomic_json(output.with_suffix(".validation.json"), result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    for name in ("root", "model-plan", "spec", "repo", "asr-metadata", "output"):
        prep.add_argument("--" + name, type=Path, required=True)
    prep.add_argument("--index", type=int, choices=(0, 1), required=True)
    prep.add_argument("--asr-name", required=True)
    prep.add_argument("--asr-kind", choices=("qwen", "whisper"), required=True)
    prep.add_argument("--hard-wall-seconds", type=int, default=14400)
    prep.add_argument("--authorization", choices=("USER-APPROVED v22-A", "USER-APPROVED v22.3-B"), default="USER-APPROVED v22-A")
    merge = commands.add_parser("assemble")
    for name in ("root", "output"):
        merge.add_argument("--" + name, type=Path, required=True)
    merge.add_argument("--shards", type=Path, nargs=2, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare_job(
            args.root,
            args.model_plan,
            args.spec,
            args.repo,
            args.asr_metadata,
            args.output,
            args.index,
            args.asr_name,
            args.asr_kind,
            args.hard_wall_seconds,
            args.authorization,
        )
    else:
        result = assemble(args.root, args.shards, args.output)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
