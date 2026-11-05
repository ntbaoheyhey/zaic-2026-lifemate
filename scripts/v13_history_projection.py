"""T031 local history-selector projection of immutable T024 records.

Reads cached observations only. No ToolEnv, model, rollout or network entry
point exists here. All failed slots remain in the fixed denominator.
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
from collections import Counter
from pathlib import Path

from v13_effect_pilot import (
    build_spec,
    canonical,
    digest,
    equal,
    rank,
    render_request,
    require,
    verify_execution,
    write_new,
)

TEMPLATE_SHA = "902fc7cf3993119dd832f2fc6469ea0e5b086c3279e425061d2530cb50326bb5"


def transform(entry, templates):
    """Validate archived facts, then move only the exact selector into history."""
    require(entry["ok"] is True, "unverified_original")
    sealed = entry["sealed"]
    spec, task = sealed["spec"], sealed["task"]
    require(rank(canonical(spec)) == sealed["spec_sha256"], "sealed_spec_changed")
    require(
        equal(build_spec(spec["slot"], entry["read_result"]), spec),
        "cached_spec_changed",
    )
    verify_execution(
        canonical(spec),
        entry["read_result"],
        entry["write_result"],
        entry["actual_calls"],
        [entry["hash_before"], entry["hash_after_read"], entry["hash_after_write"]],
    )
    require(entry["final_hash"] == entry["hash_after_write"], "final_state_changed")
    require(task["request"] == render_request(spec), "original_request_changed")
    require(
        entry["source_id"] == spec["slot"]["source_id"]
        and entry["slot_id"] == spec["slot"]["slot_id"],
        "source_identity_changed",
    )
    require(
        isinstance(task["history"], list) and isinstance(task["context"], dict),
        "invalid_input_shape",
    )
    template = templates[spec["template"]]
    values = {
        "name": json.dumps(spec["selector"]["name"], ensure_ascii=False),
        "assignee": json.dumps(spec["effect"]["after"], ensure_ascii=False),
    }
    history = template["history"].format(**values)
    request = template["request"].format(**values)
    control = {
        "id": entry["source_id"],
        "audio_text": task["request"],
        "context": copy.deepcopy(task["context"]),
        "history": copy.deepcopy(task["history"]),
    }
    treatment = copy.deepcopy(control)
    treatment["audio_text"] = request
    treatment["history"].append({"role": "user", "text": history})
    require(
        equal(treatment["history"][:-1], control["history"]), "prior_history_changed"
    )
    reference = {
        "id": entry["source_id"],
        "slot_id": entry["slot_id"],
        "tool_calls": copy.deepcopy(entry["actual_calls"]),
        "state_hash": entry["final_hash"],
        "app": spec["write"]["name"].split(".")[0],
    }
    evidence = {
        "slot_id": entry["slot_id"],
        "source_id": entry["source_id"],
        "valid": True,
        "template": spec["template"],
        "spec_sha256": sealed["spec_sha256"],
        "reference_sha256": rank(canonical(reference)),
        "context_sha256": rank(canonical(task["context"])),
        "original_history_sha256": rank(canonical(task["history"])),
        "read_result_sha256": rank(canonical(entry["read_result"])),
        "write_result_sha256": rank(canonical(entry["write_result"])),
        "original_entry_sha256": rank(canonical(entry)),
        "control_sha256": rank(canonical(control)),
        "history_input_sha256": rank(canonical(treatment)),
    }
    return control, treatment, reference, evidence


def project(entries, templates, eligible):
    require(
        bool(entries) and len({e["source_id"] for e in entries}) == len(entries),
        "distinct_fixed_sources_required",
    )
    results = []
    for entry in entries:
        try:
            require(entry["source_id"] in eligible, "ineligible_source")
            control, treatment, reference, evidence = transform(entry, templates)
            results.append(
                {
                    "control": control,
                    "history": treatment,
                    "reference": reference,
                    "evidence": evidence,
                }
            )
        except (ValueError, KeyError, TypeError) as exc:
            results.append(
                {
                    "control": None,
                    "history": None,
                    "reference": None,
                    "evidence": {
                        "slot_id": entry["slot_id"],
                        "source_id": entry["source_id"],
                        "valid": False,
                        "error": {"type": type(exc).__name__, "message": str(exc)},
                    },
                }
            )
    return results


def prepare(output):
    output = Path(output)
    require(
        not output.exists() and not output.is_absolute(),
        "fresh_relative_output_required",
    )
    ticket_path = Path("outputs/handoff/v13/tickets/T-031.json")
    ticket = json.loads(ticket_path.read_text())
    require(
        ticket["stage"] in {"approved", "running"} and ticket["decided_by"] == "ARCH",
        "approval_required",
    )
    contract = ticket["design"]["template_contract"]
    require(
        contract["sha256"] == TEMPLATE_SHA == digest(contract["path"]),
        "exact_template_contract_required",
    )
    pins = dict(ticket["design"]["dataset"]["pins"])
    original_root = Path("outputs/v13-eng/t024-effect-01")
    original_report = json.loads((original_root / "report.json").read_text())
    pins.update(original_report["receipt_sha256"])
    baseline_root = Path("outputs/v13-eng/t026-baseline-01/prepared")
    baseline_plan = json.loads((baseline_root / "plan.json").read_text())
    for name in ["inputs", "references"]:
        pins[str(baseline_root / (name + ".jsonl"))] = baseline_plan[name + "_sha256"]
    for path, expected in pins.items():
        require(digest(path) == expected, "original_evidence_changed:" + path)
    templates = json.loads(Path(contract["path"]).read_text())["templates"]
    entries = [
        json.loads(s)
        for s in (original_root / "run/journal.jsonl").read_text().splitlines()
    ]
    require(
        len(entries) == 50
        and [e["source_id"] for e in entries] == baseline_plan["ids"],
        "fixed50_order_changed",
    )
    partition = json.loads(
        Path("outputs/p4-training-partition-01/manifest.json").read_text()
    )
    heldout = json.loads(
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json").read_text()
    )
    eligible = (
        set(partition["partitions"]["train"])
        - set(partition["partitions"]["train-heldout"])
        - set(heldout["ids"])
    )
    results = project(entries, templates, eligible)
    fixed_audit = json.loads((original_root / "audit20.json").read_text())
    audit_ids = [e["slot_id"] for e in fixed_audit]
    require(audit_ids == original_report["audit_slots"], "original_audit_order_changed")
    valid = [r for r in results if r["evidence"]["valid"]]
    baseline_inputs = [
        json.loads(s) for s in (baseline_root / "inputs.jsonl").read_text().splitlines()
    ]
    baseline_refs = [
        json.loads(s)
        for s in (baseline_root / "references.jsonl").read_text().splitlines()
    ]
    for row in valid:
        index = baseline_plan["ids"].index(row["control"]["id"])
        require(equal(row["control"], baseline_inputs[index]), "direct_input_changed")
        require(equal(row["reference"], baseline_refs[index]), "reference_changed")
    output.mkdir(parents=True, exist_ok=False)
    for name in ["inputs", "references"]:
        shutil.copyfile(
            baseline_root / (name + ".jsonl"), output / ("original-" + name + ".jsonl")
        )
    for name, rows in [
        ("history-inputs", [r["history"] for r in valid]),
        ("journal", [r["evidence"] for r in results]),
    ]:
        with (output / (name + ".jsonl")).open("x") as stream:
            for row in rows:
                stream.write(canonical(row) + "\n")
    lookup = {r["evidence"]["slot_id"]: r for r in results}
    write_new(
        output / "audit20.json",
        [{"original": e, "projection": lookup[e["slot_id"]]} for e in fixed_audit],
    )
    shutil.copyfile(contract["path"], output / "templates.json")
    source_files = [Path(__file__), Path(__file__).with_name("v13_effect_pilot.py")]
    source_pins = {}
    for source in source_files:
        name = "scripts/" + source.name
        source_pins[name] = digest(source)
        target = output / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, target)
    for path in [
        ticket_path,
        Path(contract["path"]),
        Path("outputs/p4-training-partition-01/manifest.json"),
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json"),
        baseline_root / "plan.json",
    ]:
        pins[str(path)] = digest(path)
    require(
        all(digest(p) == h for p, h in pins.items()), "input_changed_during_projection"
    )
    write_new(
        output / "manifest.json",
        {
            "ticket": "T-031",
            "input_sha256": pins,
            "source_sha256": source_pins,
            "files": {
                str(p.relative_to(output)): digest(p)
                for p in sorted(output.rglob("*"))
                if p.is_file()
            },
            "ids": baseline_plan["ids"],
            "audit_slots": audit_ids,
            "runtime_sha256": baseline_plan["runtime_sha256"],
            "environment_pin_scope": "Copied original T026 initial-environment pins; no new environment read or execution",
            "models_loaded": False,
            "toolenv_created": False,
            "launch_approved": False,
        },
    )
    apps = Counter(row["reference"]["app"] for row in valid)
    report = {
        "ticket": "T-031",
        "denominator": len(results),
        "valid": len(valid),
        "failed": len(results) - len(valid),
        "apps": dict(apps),
        "templates": dict(Counter(r["evidence"]["template"] for r in valid)),
        "audit_slots": audit_ids,
        "semantic_audit": "pending ARCH",
        "manifest_sha256": digest(output / "manifest.json"),
        "model_loaded": False,
        "toolenv_created": False,
        "official_score": None,
        "original_inputs_byte_identical": digest(output / "original-inputs.jsonl")
        == baseline_plan["inputs_sha256"],
        "references_byte_identical": digest(output / "original-references.jsonl")
        == baseline_plan["references_sha256"],
        "automatic_gate": len(valid) >= 40 and len(apps) >= 3,
        "decision": "Await original20 independent semantic audit; no model/scale/train authority",
    }
    write_new(output / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(canonical(prepare(args.output)))
