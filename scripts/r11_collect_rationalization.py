"""Combine four completed, fingerprinted R3 parts without rerunning rollouts."""

import argparse
import json
from pathlib import Path

from r11_rationalize import digest, summarize

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp


def collect(plan_path, parts, output):
    if len(parts) != 4 or output.exists() or output.is_absolute():
        raise ValueError("Need four parts and a fresh relative output")
    plan = json.loads(plan_path.read_text())
    if len(plan["ids"]) != 64 or len(set(plan["ids"])) != 64:
        raise ValueError("Expected the frozen64-source plan")
    records, kept, part_ids, identities, fingerprints = [], [], set(), [], {}
    for part in parts:
        run = json.loads((part / "run.json").read_text())
        report = json.loads((part / "report.json").read_text())
        index = run["part"]
        if (
            index not in range(4)
            or index in part_ids
            or run["status"] != "complete"
            or run["plan_sha256"] != digest(plan_path)
            or run["ids"] != plan["ids"][index * 16 : (index + 1) * 16]
        ):
            raise ValueError("Incomplete, duplicate, or changed pilot part")
        part_ids.add(index)
        identities.append(
            {
                k: run[k]
                for k in (
                    "model",
                    "model_identity",
                    "fewshot",
                    "source_sha256",
                    "timeout",
                )
            }
        )
        for name in ("rollouts.jsonl", "stripped-trajectories.jsonl"):
            path = part / name
            if report["files_sha256"].get(str(path)) != digest(path):
                raise ValueError("Pilot output fingerprint changed")
        # A source has five trials; summarize validates unique (id, trial) pairs.
        current = [
            json.loads(line)
            for line in (part / "rollouts.jsonl").read_text().splitlines()
            if line.strip()
        ]
        measured = summarize(current, run["ids"])
        if any(report.get(k) != v for k, v in measured.items()):
            raise ValueError("Part report disagrees with its rollout records")
        indexed = {(r["id"], r["trial"]): r for r in current}
        accepted = read_jsonl(part / "stripped-trajectories.jsonl")
        if len(accepted) != report["kept_unique_trajectories"]:
            raise ValueError("Accepted trajectory count changed")
        signatures = set()
        for row in accepted:
            sid, trial = row["source_id"], int(row["id"].rsplit(":", 1)[-1])
            if row["id"] != f"{sid}:r3:{trial}" or trial not in range(1, 5):
                raise ValueError("Malformed accepted trajectory identity")
            record = indexed[sid, trial]
            metrics = record["metrics"]
            calls = [s["action"] for s in row["steps"]]
            signature = sid, json.dumps(calls, sort_keys=True)
            if (
                set(row) != {"id", "source_id", "item", "steps", "replay_hash"}
                or set(row["item"]) != {"context", "history", "request"}
                or calls != record["prediction"]["tool_calls"]
                or row["replay_hash"] != record["prediction"]["state_hash"]
                or metrics["score_with_recorded_timeouts"] != 1
                or not metrics["hash_valid"]
                or metrics["schema_rejections"]
                or signature in signatures
            ):
                raise ValueError(
                    "Unverified, duplicate, or unstripped accepted trajectory"
                )
            signatures.add(signature)
        records.extend(current)
        kept.extend(accepted)
        fingerprints.update(
            {str(part / n): digest(part / n) for n in ("run.json", "report.json")}
        )
    if any(identity != identities[0] for identity in identities):
        raise ValueError("Pilot model, source, fewshot or timeout differs across parts")
    result = summarize(records, plan["ids"])
    output.mkdir(parents=True)
    for name, rows in [
        ("rollouts.jsonl", records),
        ("stripped-trajectories.jsonl", kept),
    ]:
        with (output / name).open("x") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    result.update(
        completed_at=timestamp(),
        kept_unique_trajectories=len(kept),
        input_sha256={str(plan_path): digest(plan_path), **fingerprints},
        identity=identities[0],
        files_sha256={
            str(output / n): digest(output / n)
            for n in ("rollouts.jsonl", "stripped-trajectories.jsonl")
        },
    )
    atomic_json(output / "report.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--parts", type=Path, nargs=4, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = collect(args.plan, args.parts, args.output)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("samples", "new_correct_rollouts", "expand_gate_met")
            }
        )
    )


if __name__ == "__main__":
    main()
