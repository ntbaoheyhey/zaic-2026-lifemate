"""Score a complete v21 A152 measurement locally under the audio-only rule."""

import argparse
import base64
import json
import math
from pathlib import Path

from v20_g1_evaluate import sha
from v20_score_g1 import measure_panels
from v208_public import V21_AUDIO_PASS

from lifemate.run_io import atomic_json


def score(plan_path, collected, bundle, root, output):
    plan_path, collected, output = map(Path, (plan_path, collected, output))
    if output.exists():
        raise ValueError("Never repeat or overwrite an audio verdict")
    plan = json.loads(plan_path.read_text())
    spec_path = collected / "g1-spec.json"
    provenance = json.loads((collected / "input-provenance.json").read_text())
    if (
        plan.get("authorization") != "USER-APPROVED v21"
        or plan.get("training") is not False
        or plan.get("evaluation_labels_uploaded") is not False
        or plan.get("final_states_uploaded") is not False
        or provenance.get("job") != plan["job"]
        or provenance.get("parent_job") != plan["parent_job"]
        or provenance.get("plan_sha256") != sha(plan_path)
        or provenance.get("file_pins") != plan["pins"]
        or provenance.get("spec_sha256") != sha(spec_path)
        or provenance.get("training") is not False
        or provenance.get("evaluation_labels_uploaded") is not False
        or provenance.get("final_states_uploaded") is not False
        or base64.b64decode(plan["files"]["spec.json"], validate=True)
        != spec_path.read_bytes()
    ):
        raise ValueError("Audio result differs from its frozen v21 plan")
    result = measure_panels(collected, bundle, root, spec_path, ("A152",))
    panel = result["panels"]["A152"]
    eligible = (
        panel["complete"]
        and panel["expected"] == 152
        and math.isfinite(panel["score"])
        and 34.4 <= panel["score"] <= 100
        and panel["execution_errors"] == 0
    )
    collection = json.loads((collected / "collection.json").read_text())
    if collection["job"] != plan["job"]:
        raise ValueError("Audio collection belongs to another job")
    result.update(
        job=plan["job"],
        plan_sha256=sha(plan_path),
        status=V21_AUDIO_PASS if eligible else "V21_AUDIO_INELIGIBLE",
        public_candidate=bool(eligible),
        s2_disaster_pending=bool(eligible),
        promotion=False,
        gpu_hours_actual=collection["gpu_hours_actual"],
    )
    output.mkdir(parents=True)
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan-path", "collected", "bundle", "root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = score(args.plan_path, args.collected, args.bundle, args.root, args.output)
    print(json.dumps({k: v for k, v in result.items() if k != "panels"}))


if __name__ == "__main__":
    main()
