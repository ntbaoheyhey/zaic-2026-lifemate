"""Run public audio with the exact, locally eligible G1 inference stack."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path

from submission_entrypoint import runtime_config
from submission_runtime import HardWatchdog, run_guarded_samples
from v20_g1_evaluate import (
    G1AudioSample,
    inference_stack,
    sha,
    verify_files,
    verify_fit_checkpoint,
)
from v20_score_g1 import gate
from v2010_i15 import REGISTRATIONS, registration

from lifemate.data import load_runtime, read_jsonl
from lifemate.run_io import RunStore, atomic_json

FALLBACK_POLICY = "v20.10-G1-50-to-60"
V21_POLICY = "v21-audio-public"
V21_AUDIO_PASS = "V21_AUDIO_PUBLIC_CANDIDATE"
V22_POLICY = "v22-public-measurement"


def load(path):
    return json.loads(Path(path).read_text())


def fit_receipt(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()


def checked_source(reference, spec, repo):
    source = reference["source_sha256"]
    if "scripts/v20_g1_evaluate.py" not in source or any(
        not name.startswith(("scripts/", "src/")) for name in source
    ):
        raise ValueError("Missing measured G1 source identity")
    verify_files(repo, source)
    runtime_config(spec["controller"])
    inference_stack(spec)
    if "soup" in spec:
        from v23_soup import second_spec

        if reference.get("measurement_policy") != V22_POLICY:
            raise ValueError("Soup is a v23 public measurement only")
        second_spec(spec)
    return spec


def require_public_fallback(quality, spec):
    """Authorize public measurement while retaining I22_FAIL and training STOP."""
    from v2010_i15 import selected_gold_ids

    if spec.get("diagnostic") != "I22-I18":
        raise ValueError("Only the registered I22 snapshot has fallback authorization")
    registered = registration(spec)
    panels, support = quality["panels"], quality["pilot_support"]
    selected_gold_ids(spec, support["h150_ids"])
    if (
        quality.get("diagnostic") != spec["diagnostic"]
        or quality.get("status") != registered["fail"]
        or quality.get("public_candidate") is not False
        or quality.get("g1_pass") is not False
        or quality.get("g3_recipe_eligible") is not False
        or quality.get("cap_pass") is not True
        or support.get("pilot_status") != registered["pilot_status"]
        or support.get("training_sources") != registered["sources"]
        or support.get("adapter_sha256") != spec["adapter_sha256"]
        or support.get("reuse") != spec["gold_reuse"]
        or set(panels) != {"H150", "A152"}
        or any(
            panel.get("complete") is not True
            or panel.get("execution_errors") != 0
            or type(panel.get("score")) not in (int, float)
            or not math.isfinite(panel["score"])
            or not minimum <= panel["score"] <= 100
            for panel, minimum in ((panels["H150"], 50), (panels["A152"], 34.393463))
        )
        or panels["H150"]["score"] >= 60
    ):
        raise ValueError(
            "Fallback requires unchanged I22_FAIL, complete panels and STOP"
        )


def require_reference(reference, spec_path, repo):
    """No changed model, controller, alpha, or evaluated source reaches public."""
    spec_path, repo = Path(spec_path), Path(repo)
    spec = load(spec_path)
    if reference.get("measurement_policy") == V22_POLICY:
        if (
            reference.get("spec_sha256") != sha(spec_path)
            or reference.get("fit_receipt") != fit_receipt(spec)
            or reference.get("training") is not False
            or reference.get("promotion") is not False
            or reference.get("watchdog_seconds") != 50
            or reference.get("batch_all_sample_clips") is not True
            or reference.get("asr_kind") not in {"qwen", "whisper"}
            or not reference.get("asr_name")
            or spec.get("inference_transform") != "untied-merge-cache-i10"
        ):
            raise ValueError("v22 public requires its pinned inference configuration")
        # Public is a measurement in v22; dev scores and failure counts do not
        # determine eligibility, including for all-data ship checkpoints.
        return checked_source(reference, spec, repo)
    if reference.get("measurement_policy") == V21_POLICY:
        quality = reference["quality"]
        panel = quality["panels"]["A152"]
        if (
            panel.get("complete") is not True
            or type(panel.get("score")) not in (int, float)
            or not math.isfinite(panel["score"])
            or not 34.4 <= panel["score"] <= 100
            or panel.get("execution_errors") != 0
            or quality.get("status") != V21_AUDIO_PASS
            or quality.get("public_candidate") is not True
            or quality.get("spec_sha256") != sha(spec_path)
            or quality.get("alpha") != spec["alpha"]
            or reference.get("spec_sha256") != sha(spec_path)
            or reference.get("fit_receipt") != fit_receipt(spec)
            or reference.get("training") is not False
            or reference.get("promotion") is not False
            or reference.get("s2_disaster_pending") is not True
            or spec.get("inference_transform") != "untied-merge-cache-i10"
        ):
            raise ValueError("v21 public requires complete A152 >=34.4 and zero errors")
        return checked_source(reference, spec, repo)
    if "measurement_policy" in reference:
        raise ValueError("Unknown public measurement policy")
    if reference.get("final_training") is not None:
        if reference["final_training"] == "G3-lite":
            from v21_g3_lite import require_final
        elif reference["final_training"] == "G3":
            from v2010_g3_public import require_final
        else:
            raise ValueError("Unknown final training purpose")

        require_final(reference, spec)
        if reference["spec_sha256"] != sha(spec_path):
            raise ValueError("Final checkpoint spec changed")
        return checked_source(reference, spec, repo)
    quality = reference["quality"]
    panels = quality["panels"]
    diagnostic = reference.get("diagnostic") == "F1-I10-E6"
    retained_pilot = reference.get("diagnostic") in REGISTRATIONS
    fallback = reference.get("fallback_public") == FALLBACK_POLICY
    if "fallback_public" in reference and not fallback:
        raise ValueError("Unknown public fallback policy")
    if fallback and (
        not retained_pilot
        or reference.get("s2_disaster_pending") is not True
        or reference.get("g1_pass") is not False
        or reference.get("g3_recipe_eligible") is not False
    ):
        raise ValueError("Fallback must retain failed G1 and pending public S2")
    if retained_pilot != (spec.get("diagnostic") in REGISTRATIONS) or (
        retained_pilot and reference["diagnostic"] != spec["diagnostic"]
    ):
        raise ValueError("I15 checkpoint cannot be reclassified as a G1 pass")
    if reference.get("diagnostic") not in (None, "F1-I10-E6", *REGISTRATIONS):
        raise ValueError("Unknown public measurement purpose")
    if retained_pilot:
        from v2010_i15 import require_diagnostic

        (require_public_fallback if fallback else require_diagnostic)(quality, spec)
    if diagnostic:
        from v2010_f1 import require_diagnostic

        require_diagnostic(quality, reference["fit_support"], spec)
    for name in ("A152",) if diagnostic else ("H150", "A152"):
        panel = panels[name]
        if (
            panel.get("complete") is not True
            or type(panel.get("score")) not in (int, float)
            or not math.isfinite(panel["score"])
            or not 0 <= panel["score"] <= 100
            or panel.get("execution_errors") != 0
        ):
            raise ValueError("Require complete finite G1 panels with zero errors")
    verdict = (
        registration(spec)["fail" if fallback else "pass"]
        if retained_pilot
        else "F1_AUDIO_PASS"
        if diagnostic
        else gate(panels["H150"], panels["A152"])
    )
    if (
        (
            not fallback
            and verdict
            not in {"PASS", "FALLBACK_PUBLIC", "F1_AUDIO_PASS", "I15_PASS", "I22_PASS"}
        )
        or quality["status"] != verdict
        or quality["public_candidate"] is not (not fallback)
        or reference.get("training") is not False
        or reference.get("promotion") is not False
        or quality["spec_sha256"] != sha(spec_path)
        or reference["spec_sha256"] != sha(spec_path)
        or quality["alpha"] != spec["alpha"]
        or reference["fit_receipt"] != fit_receipt(spec)
        or spec["alpha"] not in (0.5, 0.75, 1.0)
    ):
        raise ValueError("Public requires the unchanged G1 pass or stated fallback")
    return checked_source(reference, spec, repo)


def prepare_reference(
    eval_plan, collected, quality_path, repo, output, *, fallback_public=False
):
    """Create a small reference without labels, per-sample scores, or test data."""
    eval_plan, collected, quality_path, output = map(
        Path, (eval_plan, collected, quality_path, output)
    )
    if output.exists():
        raise ValueError("Never overwrite a public reference")
    plan, provenance, quality = (
        load(eval_plan),
        load(collected / "input-provenance.json"),
        load(quality_path),
    )
    spec_path = collected / "g1-spec.json"
    spec = load(spec_path)
    v21 = plan.get("authorization") == "USER-APPROVED v21"
    diagnostic = plan.get("audio_only") is True and not v21
    retained_pilot = plan.get("diagnostic") in REGISTRATIONS
    if (
        provenance["job"] != plan["job"]
        or provenance["parent_job"] != plan["parent_job"]
        or provenance["plan_sha256"] != sha(eval_plan)
        or provenance["file_pins"] != plan["pins"]
        or provenance["spec_sha256"] != sha(spec_path)
        or provenance.get("training") is not False
        or provenance.get("evaluation_labels_uploaded") is not False
        or provenance.get("final_states_uploaded") is not False
        or base64.b64decode(plan["files"]["spec.json"], validate=True)
        != spec_path.read_bytes()
    ):
        raise ValueError("G1 evaluation provenance differs from its frozen plan")
    if diagnostic and (
        quality.get("diagnostic") != "F1-I10-E6"
        or quality.get("plan_sha256") != sha(eval_plan)
        or quality.get("fit_verdict_sha256") != plan.get("fit_verdict_sha256")
    ):
        raise ValueError("F1 diagnostic provenance differs from its audio gate")
    if retained_pilot and (
        quality.get("diagnostic") != plan["diagnostic"]
        or quality.get("plan_sha256") != sha(eval_plan)
    ):
        raise ValueError("I15 diagnostic provenance differs from its saved gate")
    if v21 and (
        quality.get("plan_sha256") != sha(eval_plan)
        or fallback_public
        or plan.get("training") is not False
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
    ):
        raise ValueError("v21 audio provenance differs from its measured plan")
    measured_panels = (
        (("A152", "audio", 152),)
        if diagnostic or v21
        else (
            (
                "H150",
                "gold",
                150 - registration(plan)["count"] if retained_pilot else 150,
            ),
            ("A152", "audio", 152),
        )
    )
    for name, mode, count in measured_panels:
        run = load(collected / (name + ".run.json"))
        if (
            run.get("status") != "complete"
            or run.get("panel") != name
            or run.get("mode") != mode
            or run.get("samples") != count
            or run.get("spec_sha256") != sha(spec_path)
            or run.get("fit_receipt") != fit_receipt(spec)
            or run.get("stack") != inference_stack(spec)
        ):
            raise ValueError("Require the complete measured G1 run sidecars")
    reference = {
        "training": False,
        "promotion": False,
        "evaluation_job": plan["job"],
        "evaluation_plan_sha256": sha(eval_plan),
        "quality_report_sha256": sha(quality_path),
        "spec_sha256": sha(spec_path),
        "fit_receipt": fit_receipt(spec),
        "model": plan["model"],
        "packages": plan["packages"],
        "template_sha256": plan["template_sha256"],
        "source_sha256": {
            name: value
            for name, value in plan["pins"].items()
            if name.startswith(("scripts/", "src/"))
        },
        "quality": {
            key: quality[key]
            for key in ("status", "public_candidate", "alpha", "spec_sha256")
        },
    }
    reference["quality"]["panels"] = {
        name: {
            key: panel[key]
            for key in ("complete", "score", "execution_errors", "timeouts")
        }
        for name, panel in quality["panels"].items()
    }
    if v21:
        reference.update(measurement_policy=V21_POLICY, s2_disaster_pending=True)
    if diagnostic:
        reference.update(diagnostic="F1-I10-E6", fit_support=quality["fit_support"])
        reference["quality"].update(
            g1_pass=quality["g1_pass"], g3_recipe_eligible=quality["g3_recipe_eligible"]
        )
    if retained_pilot:
        reference["diagnostic"] = plan["diagnostic"]
        reference["quality"].update(
            {
                key: quality[key]
                for key in (
                    "diagnostic",
                    "g1_pass",
                    "g3_recipe_eligible",
                    "pilot_support",
                    "cap_pass",
                )
            }
        )
    if fallback_public:
        reference.update(
            fallback_public=FALLBACK_POLICY,
            s2_disaster_pending=True,
            g1_pass=False,
            g3_recipe_eligible=False,
        )
    require_reference(reference, spec_path, repo)
    atomic_json(output, reference)
    return reference


def prepare_input(root, reference_path, spec_path, repo, output, index):
    """Copy one ordinal shard only after the actual checkpoint's local gate."""
    from kaggle_public_shards import prepare_shard

    output = Path(output)
    require_reference(load(reference_path), spec_path, repo)
    if type(index) is not int or index not in (0, 1):
        raise ValueError("Use exactly the two original-order public shards")
    if output.exists():
        raise ValueError("Never overwrite public input")
    prepared = prepare_shard(root, output / "data", index)
    rows = read_jsonl(output / "data/public_test/public_test.jsonl")
    if len(rows) != 317:
        raise ValueError("Require one half of the original 634 public inputs")
    runtime = load_runtime(output / "data", "public_test")
    manifest = {
        **prepared,
        "reference_sha256": sha(reference_path),
        "spec_sha256": sha(spec_path),
        "training_eligible": False,
        "initial_state_hashes": {
            row["id"]: runtime.ToolEnv(
                "public_test", row["id"], root=output / "data"
            ).get_state_hash()
            for row in rows
        },
        "files_sha256": {
            str(p.relative_to(output)): sha(p)
            for p in sorted(output.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts
        },
    }
    atomic_json(output / "manifest.json", manifest)
    return manifest


def run(
    bundle,
    reference_path,
    spec_path,
    repo,
    training,
    base,
    asr,
    output,
    *,
    soup_training=None,
):
    bundle, output = Path(bundle), Path(output)
    if output.exists():
        raise ValueError("Never repeat public predictions")
    reference = load(reference_path)
    spec = require_reference(reference, spec_path, repo)
    v22 = reference.get("measurement_policy") == V22_POLICY
    manifest = load(bundle / "manifest.json")
    if (
        manifest["reference_sha256"] != sha(reference_path)
        or manifest["spec_sha256"] != sha(spec_path)
        or manifest.get("training_eligible") is not False
        or manifest.get("count") != 2
        or manifest.get("index") not in (0, 1)
        or manifest.get("samples") != 317
    ):
        raise ValueError("Public input differs from its gated preparation")
    verify_files(bundle, manifest["files_sha256"])
    verify_fit_checkpoint(training, base, spec)
    if ("soup" in spec) != (soup_training is not None):
        raise ValueError(
            "Soup spec and second training output must be supplied together"
        )
    if soup_training is not None:
        from v23_soup import second_spec

        verify_fit_checkpoint(soup_training, base, second_spec(spec))
    verify_files(asr, spec["asr_sha256"], linked_root="/kaggle/input")
    rows = read_jsonl(bundle / "data/public_test/public_test.jsonl")
    ids = [row["id"] for row in rows]
    if (
        len(ids) != 317
        or len(set(ids)) != 317
        or hashlib.sha256("\n".join(ids).encode()).hexdigest()
        != manifest["selection_sha256"]
        or set(manifest["initial_state_hashes"]) != set(ids)
    ):
        raise ValueError("Public shard selection changed")
    settings = {
        "root": str(bundle / "data"),
        "split": "public_test",
        "model": str(base),
        "asr_model": str(asr),
        "config": runtime_config(
            {**spec["controller"], "timeout": 50} if v22 else spec["controller"],
            measurement_budget=v22,
        ),
        "cuda_attention": "memory-efficient",
        "cuda_dtype": "float16",
        "fewshot": None,
        "initial_state_hashes": manifest["initial_state_hashes"],
        "training": str(training),
        "fit_spec": spec,
    }
    if soup_training is not None:
        settings["soup_training"] = str(soup_training)
    metadata = {
        "mode": "live-audio",
        "split": "public_test",
        "samples": len(ids),
        "reference_sha256": sha(reference_path),
        "spec_sha256": sha(spec_path),
        "bundle_sha256": sha(bundle / "manifest.json"),
        "source_sha256": reference["source_sha256"],
        "runner_sha256": sha(Path(__file__)),
        "fit_receipt": fit_receipt(spec),
        "stack": inference_stack(spec),
        "index": manifest["index"],
        "count": 2,
        "status": "running",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    if v22:
        from v21_offline_guard import install
        from v22_asr_task_eval import PairedASRSample

        install()
        settings["asr_kind"] = reference["asr_kind"]
        metadata.update(
            measurement_policy=V22_POLICY,
            watchdog_seconds=50,
            controller_seconds=50,
            batch_all_sample_clips=True,
            asr_name=reference["asr_name"],
            asr_kind=reference["asr_kind"],
        )
        watchdog = HardWatchdog(
            PairedASRSample,
            settings,
            startup=1200,
            seconds=50,
            measurement_budget=True,
        )
    else:
        watchdog = HardWatchdog(G1AudioSample, settings, startup=1200)
    with RunStore(output, metadata, ids, resume=False) as store:
        run_guarded_samples(rows, store, watchdog, output.with_suffix(".watchdog"))
        store.update_metadata(
            {"status": "complete", "model_load_seconds": watchdog.load_seconds}
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    reference = commands.add_parser("reference")
    for name in ("eval-plan", "collected", "quality", "repo", "output"):
        reference.add_argument("--" + name, type=Path, required=True)
    reference.add_argument("--fallback-public", action="store_true")
    preparation = commands.add_parser("prepare-input")
    for name in ("root", "reference", "spec", "repo", "output"):
        preparation.add_argument("--" + name, type=Path, required=True)
    preparation.add_argument("--index", type=int, choices=(0, 1), required=True)
    runtime = commands.add_parser("run")
    runtime.add_argument("--soup-training", type=Path)
    for name in (
        "bundle",
        "reference",
        "spec",
        "repo",
        "training",
        "base",
        "asr",
        "output",
    ):
        runtime.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.command == "reference":
        prepare_reference(
            args.eval_plan,
            args.collected,
            args.quality,
            args.repo,
            args.output,
            fallback_public=args.fallback_public,
        )
    elif args.command == "prepare-input":
        prepare_input(
            args.root, args.reference, args.spec, args.repo, args.output, args.index
        )
    else:
        run(
            args.bundle,
            args.reference,
            args.spec,
            args.repo,
            args.training,
            args.base,
            args.asr,
            args.output,
            soup_training=args.soup_training,
        )


if __name__ == "__main__":
    main()
