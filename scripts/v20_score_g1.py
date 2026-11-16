"""Score each G1 checkpoint locally against the unchanged held-out gates."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from v20_score_g0 import collect_panel, rollout_metric, sha

from lifemate.data import load_runtime, read_jsonl, tools_from_catalog
from lifemate.run_io import atomic_json


def gate(h150, a152):
    if not h150["complete"] or not a152["complete"]:
        return "INCOMPLETE"
    if h150["execution_errors"] or a152["execution_errors"]:
        return "FAIL"
    if a152["score"] < 34.393463:
        return "FAIL"
    if h150["score"] >= 60:
        return "PASS"
    return "FALLBACK_PUBLIC" if h150["score"] >= 50 else "RETURN_G0_BUG"


def measure_panels(collected, bundle, root, spec_path, names=("H150", "A152")):
    """Measure requested panels without assigning a training or public gate."""
    collected, bundle, root, spec_path = map(Path, (collected, bundle, root, spec_path))
    if not names or len(set(names)) != len(names) or set(names) - {"H150", "A152"}:
        raise ValueError("Require distinct registered held-out panels")
    spec = json.loads(spec_path.read_text())
    if sha(bundle / "manifest.json") != spec["evaluation_manifest_sha256"]:
        raise ValueError("Held-out manifest differs from the evaluation spec")
    manifest = json.loads((bundle / "manifest.json").read_text())
    fit_receipt = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    runtime, catalog = load_runtime(root, "train"), tools_from_catalog(root, "train")
    result = {"spec_sha256": sha(spec_path), "alpha": spec["alpha"], "panels": {}}
    for panel in names:
        ids = manifest["panels"][panel]
        predictions = collected / f"{panel}.jsonl"
        measured = collect_panel([predictions], ids)
        for trace in measured["traces"].values():
            if trace.get("fit_receipt") != fit_receipt and not (
                trace.get("execution_error") or trace.get("timed_out")
            ):
                raise ValueError("Prediction came from another checkpoint or alpha")
        # Successful and watchdog outcomes share the pinned RunStore sidecar.
        if measured["predictions"] or measured["traces"]:
            meta = json.loads(predictions.with_suffix(".run.json").read_text())
            if (
                meta.get("spec_sha256") != sha(spec_path)
                or meta.get("fit_receipt") != fit_receipt
            ):
                raise ValueError("Evaluation run metadata changed")
        result["panels"][panel] = rollout_metric(
            measured, ids, root, raw, catalog, runtime
        )
    return result


def score(collected, bundle, root, spec_path, output):
    output = Path(output)
    if output.exists():
        raise ValueError("Never overwrite a checkpoint verdict")
    result = measure_panels(collected, bundle, root, spec_path)
    result["status"] = gate(result["panels"]["H150"], result["panels"]["A152"])
    result["g3_recipe_eligible"] = result["status"] == "PASS"
    result["public_candidate"] = result["status"] in {"PASS", "FALLBACK_PUBLIC"}
    result["promotion"] = False  # Public score, replication and S2 remain separate.
    output.mkdir(parents=True)
    atomic_json(output / "report.json", result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("collected", "bundle", "root", "spec", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    result = score(a.collected, a.bundle, a.root, a.spec, a.output)
    print(json.dumps({k: v for k, v in result.items() if k != "panels"}))


if __name__ == "__main__":
    main()
