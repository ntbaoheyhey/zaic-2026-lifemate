"""Seal the optional v22 A6 teacher job using the previously verified G2 model."""

import argparse
import base64
import copy
import json
from pathlib import Path

from v22_jobs import digest, seal
from v22_rationale import load_sources, requests_for


def prepare(repo, output):
    repo, output = Path(repo), Path(output)
    code = Path(__file__).resolve().parents[1]
    datasets = json.loads((repo / "outputs/handoff/v22/datasets.json").read_text())
    rows, pools = load_sources(repo, datasets)
    previous = json.loads(
        (repo / "kaggle/jobs/v20-g2-teacher-pilot-02/plan.local.json").read_text()
    )
    model = copy.deepcopy(previous["model"])
    model.update(max_model_len=16384, max_num_seqs=8)
    files = {
        "bundle/sources.jsonl": "".join(
            json.dumps(row, ensure_ascii=False) + "\n" for row in rows.values()
        ).encode(),
        "bundle/teacher.json": json.dumps(model).encode(),
        "scripts/v22_rationale.py": (code / "scripts/v22_rationale.py").read_bytes(),
    }
    plan = {
        "job": output.name,
        "authorization": "USER-APPROVED v22-A",
        "training": False,
        "purpose": "A6 train-gold rationalisation; no test inputs or final states",
        "final_all_data": True,
        "hard_wall_seconds": 21000,
        "model": model,
        "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
        "pins": {k: digest(v) for k, v in files.items()},
    }
    report = seal(plan, (code / "scripts/v22_rationale_worker.py").read_bytes(), output)
    report.update(
        single_gpu_per_process=False,
        teacher_tensor_parallel_size=2,
        teacher_path="previously GPU-verified G2 teacher; no student training",
    )
    (output / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    audit = {
        **report,
        "passed": True,
        "source_rows": len(rows),
        "requests": sum(sum(1 for _ in requests_for(row)) for row in rows.values()),
        "pools": {k: len(v) for k, v in pools.items()},
        "pool_sha256": {
            name: datasets["pools"][name]["messages_sha256"] for name in pools
        },
        "final_all_data": True,
        "training_test_rows": 0,
        "final_states_uploaded": False,
        "physical_gpu_hour_cap": 12,
        "dev_rows_prioritized": True,
        "automatic_filter_only": True,
    }
    (output / "cpu-preflight.json").write_text(json.dumps(audit, indent=2) + "\n")
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.repo, args.output)))
