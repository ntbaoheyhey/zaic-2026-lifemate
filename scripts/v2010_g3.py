"""Conditional one-epoch G3 warm start from a measured passing stability arm."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

from v2010_epoch import decision
from v2010_stable import AUTHORIZATION, CAPS, GUARD, fingerprint, sha

CUTOFF = "2026-11-13T06:00:00+07:00"


def validate_start(plan, config, *, now=None):
    if "continuation" not in plan:
        now = now or datetime.now().astimezone()
        if now >= datetime.fromisoformat(CUTOFF):
            raise ValueError(
                "The G3 launch cutoff has passed; retain measured fallback"
            )
    if plan.get("phase") != "G3" or config.get("launch_cutoff") != CUTOFF:
        raise ValueError("Wrong G3 launch contract")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def verify_support(support):
    from v2010_stable import recipe as parent_recipe

    parent, spec = support["config"], support["spec"]
    measured = decision(
        support["quality"], support["context"], support["collection"], support["wall"]
    )
    checkpoint = support["checkpoint"]
    if (
        parent.get("fit_arm") not in CAPS
        or parent.get("variant") != "G1"
        or not measured["g1_pass"]
        or any(support["verdict"].get(k) != v for k, v in measured.items())
        or support["verdict"].get("spec_sha256") != support["spec_sha256"]
        or measured["arm"] != parent["fit_arm"]
        or measured["parent_job"] != parent["job"]
        or spec["job"] != parent["job"]
        or checkpoint.get("complete") is not True
        or checkpoint.get("epoch") != measured["epoch"]
        or checkpoint.get("sources") != len(parent["source_ids"])
        or checkpoint.get("adapter_sha256") != spec["adapter_sha256"]
        or not {"adapter_config.json", "adapter_model.safetensors"}
        <= set(spec["adapter_sha256"])
        or spec.get("checkpoint_complete") is not True
        or spec.get("alpha") != 1.0
        or spec.get("inference_transform") != "untied-merge-cache-i10"
        or spec.get("controller") != parent["controller"]
        or support["spec_digest"] != digest(spec)
    ):
        raise ValueError("G3 requires the exact clean passing S-arm checkpoint")
    parent_recipe(parent, support["parent_sources"])
    return parent


def recipe(config, rows):
    parent = verify_support(config["g1_support"])
    changed = {
        "job",
        "fit_arm",
        "variant",
        "epochs",
        "learning_rate",
        "source_ids",
        "messages_sha256",
        "excluded_ancestry",
        "epoch_one_gate",
        "g1_support",
        "g3_manifest",
        "g3_projection",
        "probe_ids",
        "hard_wall_seconds",
        "attempt_cap_seconds",
        "resume_directory",
        "warm_start_directory",
        "launch_cutoff",
        "initiative",
        "prefix_support",
        "warm_start_spec",
    }
    if {k: v for k, v in config.items() if k not in changed} != {
        k: v for k, v in parent.items() if k not in changed
    }:
        raise ValueError("G3 must keep the winning S-arm training recipe")
    ids = [r["id"] for r in rows]
    manifest, forecast = config["g3_manifest"], config["g3_projection"]
    share = {"S1": 0.3, "S2": 0.3, "S3": 0.0, "S4": 0.1, "I18": 0.3}[parent["fit_arm"]]
    if (
        config.get("authorization") != AUTHORIZATION
        or config.get("variant") != "G3"
        or config.get("fit_arm") != "G3"
        or config.get("epochs") != 1
        or config.get("learning_rate") != parent["learning_rate"] / 2
        or config.get("collapse_guard") != GUARD
        or config.get("attempt_cap_seconds") != 43200
        or config.get("excluded_ancestry") != []
        or config.get("launch_cutoff") != CUTOFF
        or "epoch_one_gate" in config
        or any(k in config for k in ("initiative", "prefix_support", "warm_start_spec"))
        or not ids
        or len(set(ids)) != len(ids)
        or ids != config["source_ids"]
        or len(ids) != manifest.get("sources")
        or manifest.get("kinds", {}).get("gold") != 1545
        or dict(Counter(r.get("kind") for r in rows)) != manifest["kinds"]
        or manifest.get("g3_frozen") is not True
        or manifest.get("g1_eligible") is not False
        or manifest.get("masked_fraction") != share
        or manifest.get("messages_sha256") != config["messages_sha256"]
        or sum(bool(r.get("function_masked")) for r in rows) != round(len(rows) * share)
        or len(set(config["probe_ids"])) != 20
        or not set(config["probe_ids"]) <= set(ids)
        or not set(config["probe_ids"]) <= set(parent["excluded_ancestry"])
    ):
        raise ValueError(
            "Require one full G3 epoch, half LR and the fixed diagnostic guard"
        )
    values = [
        forecast[k]
        for k in (
            "training_seconds",
            "segment_overhead_seconds",
            "public_evaluation_seconds",
        )
    ]
    if (
        any(
            not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0
            for x in values
        )
        or sum(values) > 43200
        or forecast.get("segments") != math.ceil(len(rows) / GUARD["sources"])
        or forecast.get("messages_sha256") != config["messages_sha256"]
        or forecast.get("parent_fingerprint") != fingerprint(parent)
        or not forecast.get("input_pins")
        or not 0 < config["hard_wall_seconds"] <= 43200 - values[2]
    ):
        raise ValueError(
            "Measured G3 training, every guard and public evaluation must fit12h"
        )
    return {
        "epochs": 1,
        "stop_loss": None,
        "epoch_checkpoints": False,
        "schedule_total_updates": math.ceil(
            len(rows) / config["gradient_accumulation"]
        ),
    }


def final_rows(rows, arm):
    """Retain every accepted row; only adjust the winning masking share."""
    from v2010_prepare import unmask

    if arm in ("S1", "S2", "I18"):
        return copy.deepcopy(rows)
    masked = sorted(
        (r["id"] for r in rows if r.get("function_masked")),
        key=lambda sid: hashlib.sha256(("v20-g3-mask:" + sid).encode()).hexdigest(),
    )
    keep = set(masked[: round(len(rows) * 0.1)] if arm == "S4" else [])
    if arm == "S4" and len(keep) != round(len(rows) * 0.1):
        raise ValueError("Candidate lacks the retained masks required by S4")
    return [copy.deepcopy(r) if r["id"] in keep else unmask(r) for r in rows]


def checked_collection(folder):
    receipt = load(folder / "collection.json")
    if receipt.get("cap_pass") is not True:
        raise ValueError("Measured source exceeded its budget")
    for name, expected in receipt["files_sha256"].items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()) or sha(path) != expected:
            raise ValueError("Measured source collection changed")
    return receipt


def prepare(
    repo,
    parent_plan,
    collected,
    guard,
    evaluation,
    verdict,
    candidate,
    projection,
    output,
):
    from v208_prepare import seal

    (
        repo,
        parent_plan,
        collected,
        guard,
        evaluation,
        verdict,
        candidate,
        projection,
        output,
    ) = map(
        Path,
        (
            repo,
            parent_plan,
            collected,
            guard,
            evaluation,
            verdict,
            candidate,
            projection,
            output,
        ),
    )
    if output.exists():
        raise ValueError("Never overwrite a G3 preparation")
    parent = load(parent_plan)
    files = {k: base64.b64decode(v, validate=True) for k, v in parent["files"].items()}
    if {k: hashlib.sha256(v).hexdigest() for k, v in files.items()} != parent["pins"]:
        raise ValueError("Sealed source recipe changed")
    cfg = json.loads(files["bundle/config.json"])
    original = copy.deepcopy(cfg)
    source_rows = [
        json.loads(line) for line in files["bundle/messages.jsonl"].splitlines()
    ]
    checked_collection(collected)
    checked_collection(evaluation)
    report, context = load(verdict / "report.json"), load(verdict / "context.json")
    spec = load(evaluation / "g1-spec.json")
    provenance = load(collected / "input-provenance.json")
    record = (collected / spec["checkpoint_record"]).resolve()
    if not record.is_relative_to(collected.resolve()):
        raise ValueError("Checkpoint path escapes collection")
    checkpoint = load(record)
    trained_config = dict(checkpoint["source_config"])
    trained_config.pop("resume_directory", None)
    if (
        parent.get("phase") != "G1"
        or trained_config != original
        or report["parent_plan_sha256"] != sha(parent_plan)
        or report["guard_report_sha256"] != sha(guard / "report.json")
        or report["quality_sha256"] != sha(verdict / "quality/report.json")
        or report["context_sha256"] != sha(verdict / "context.json")
        or report["spec_sha256"] != sha(evaluation / "g1-spec.json")
        or load(evaluation / "input-provenance.json")["spec_sha256"]
        != report["spec_sha256"]
        or load(evaluation / "collection.json") != load(verdict / "collection.json")
        or load(evaluation / "wall-result.json") != load(verdict / "wall.json")
        or context["prior_charged_seconds"]
        != load(guard / "report.json")["charged_seconds"]
        or provenance["job"] != parent["job"]
        or provenance["plan_sha256"] != sha(parent_plan)
        or provenance["file_pins"] != parent["pins"]
        or spec["training_provenance_sha256"]
        != sha(collected / "input-provenance.json")
        or spec["checkpoint_record_sha256"] != sha(record)
    ):
        raise ValueError(
            "G1 clean verdict is not bound to the retained source checkpoint"
        )
    quality = load(verdict / "quality/report.json")
    support = {
        "config": original,
        "parent_sources": [
            {k: r[k] for k in ("id", "parent_id", "kind", "function_masked") if k in r}
            for r in source_rows
        ],
        "spec": spec,
        "spec_sha256": sha(evaluation / "g1-spec.json"),
        "spec_digest": digest(spec),
        "quality": {
            "public_candidate": quality["public_candidate"],
            "panels": {
                name: {k: panel[k] for k in ("complete", "score", "execution_errors")}
                for name, panel in quality["panels"].items()
            },
        },
        "context": context,
        "collection": {
            k: load(verdict / "collection.json")[k] for k in ("job", "gpu_hours_actual")
        },
        "wall": load(verdict / "wall.json"),
        "verdict": report,
        "checkpoint": {
            k: checkpoint[k] for k in ("epoch", "sources", "complete", "adapter_sha256")
        },
        "parent_plan_sha256": sha(parent_plan),
        "local_verdict_sha256": sha(verdict / "report.json"),
    }
    verify_support(support)
    manifest = load(candidate / "manifest.json")
    if sha(candidate / "messages.jsonl") != manifest["messages_sha256"]:
        raise ValueError("Accepted G3 candidate changed")
    rows = final_rows(
        [
            json.loads(line)
            for line in (candidate / "messages.jsonl").read_text().splitlines()
        ],
        cfg["fit_arm"],
    )
    messages = b"".join(
        json.dumps(r, ensure_ascii=False).encode() + b"\n" for r in rows
    )
    message_pin = hashlib.sha256(messages).hexdigest()
    forecast = load(projection)
    for name, expected in forecast["input_pins"].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo.resolve()) or sha(path) != expected:
            raise ValueError("Measured throughput projection inputs changed")
    share = {"S1": 0.3, "S2": 0.3, "S3": 0.0, "S4": 0.1, "I18": 0.3}[cfg["fit_arm"]]
    frozen = dict(
        manifest, messages_sha256=message_pin, masked_fraction=share, g3_frozen=True
    )
    frozen["masked_sources"] = {"total": round(len(rows) * share)}
    probe_ids = json.loads(files["bundle/evaluation/config.json"])["panels"]["h20"]
    cfg.update(
        job=output.name,
        variant="G3",
        fit_arm="G3",
        epochs=1,
        learning_rate=cfg["learning_rate"] / 2,
        source_ids=[r["id"] for r in rows],
        messages_sha256=message_pin,
        excluded_ancestry=[],
        g1_support=support,
        g3_manifest=frozen,
        g3_projection=forecast,
        probe_ids=probe_ids,
        attempt_cap_seconds=43200,
        hard_wall_seconds=min(
            12600, int(43200 - forecast["public_evaluation_seconds"])
        ),
        launch_cutoff=CUTOFF,
    )
    cfg.pop("epoch_one_gate", None)
    for name in ("initiative", "prefix_support", "warm_start_spec"):
        cfg.pop(name, None)
    recipe(cfg, rows)
    # Only aggregate gate evidence and visible H20 inputs travel with training.
    for name in list(files):
        if (
            name.startswith(("g1-evaluation/", "asr/"))
            or name == "bundle/asr-manifest.json"
        ):
            del files[name]
        elif name.startswith(("scripts/", "src/")):
            files[name] = (repo / name).read_bytes()
    for module in (
        "v2010_g3",
        "v2010_epoch",
        "v2010_stable",
        "v2010_runtime",
        "v208_g1_eval_worker",
    ):
        name = "scripts/" + module + ".py"
        files[name] = (repo / name).read_bytes()
    files["bundle/config.json"] = json.dumps(cfg).encode()
    files["bundle/messages.jsonl"] = messages
    plan = {
        k: copy.deepcopy(parent[k]) for k in ("model", "template_sha256", "packages")
    }
    plan.update(
        job=output.name,
        phase="G3",
        stability_segment=True,
        hard_wall_seconds=cfg["hard_wall_seconds"],
        training_seconds=min(11000, cfg["hard_wall_seconds"] - 1600),
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    )
    return seal(plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "parent-plan",
        "collected",
        "guard",
        "evaluation",
        "verdict",
        "candidate",
        "projection",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    print(json.dumps(prepare(**vars(parser.parse_args()))))


if __name__ == "__main__":
    main()
