"""Reserve the v7 full dev-B audio pair once, with a journal before either run."""

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

from autopilot_state import append_experiment, now, update_state
from reserve_g1_pair import command_fingerprint

PURPOSE = "v7-audio-confirmation"


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def eligibility(best, control, summary):
    """Only a retained full dev-A audio result can open the v7 confirmation."""
    runs = summary.get("report", {}).get("runs", [])
    if (
        control.get("id") != "C1+L3+E5+L5"
        or best.get("id") == control.get("id")
        or summary.get("decision") != "keep"
        or not summary.get("gate", {}).get("passed")
        or summary.get("report", {}).get("partition") != "dev-A"
        or len(runs) != 2
        or any(r.get("samples") != 152 or r.get("mode") != "live-audio" for r in runs)
        or summary.get("report", {}).get("paired", {}).get("samples") != 152
    ):
        raise ValueError("Requires retained full152 audio and the v7 L5 baseline")
    score = best["scores_mac"]["dev_a_audio"]
    baseline = control["scores_mac"]["dev_a_audio"]
    if (
        not all(type(v) in (int, float) and math.isfinite(v) for v in (score, baseline))
        or runs[1].get("score") != score
        or score - baseline < 3.0
    ):
        raise ValueError("Current BEST must improve L5 audio by at least three points")
    return {
        "best_id": best["id"],
        "delta_points": score - baseline,
        "best_canonical_sha256": fingerprint(best),
        "control_canonical_sha256": fingerprint(control),
        "summary_canonical_sha256": fingerprint(summary),
    }


def records_for(members):
    if set(members) != {"control", "candidate"}:
        raise ValueError("Exactly control and candidate are required")
    records = {}
    for role, member in members.items():
        command = member.get("command")
        if (
            not isinstance(member.get("id"), str)
            or not member["id"]
            or not isinstance(command, list)
            or not command
            or not all(isinstance(v, str) for v in command)
        ):
            raise ValueError("Each member needs an ID and exact command")
        for option, value in (
            ("--partition", "dev-B"),
            ("--asr-backend", "mlx"),
            ("--manifest", "outputs/dev-ab.json"),
        ):
            if command.count(option) != 1 or command[command.index(option) + 1 :][
                :1
            ] != [value]:
                raise ValueError("Members must be full dev-B live audio commands")
        if command.count("--asr-model") != 1 or any(
            token.split("=", 1)[0] in {"--transcripts", "--limit"} for token in command
        ):
            raise ValueError("Gold, cached transcripts and subsets are forbidden")
        for option in ("--partition", "--manifest", "--asr-backend", "--asr-model"):
            if any(token.startswith(option + "=") for token in command):
                raise ValueError("Ambiguous duplicate options are forbidden")
            values = command[command.index(option) + 1 :][:1]
            if not values or values[0].startswith("--"):
                raise ValueError("Each audio option requires a value")
        records[role] = {
            "id": member["id"],
            "partition": "dev-B",
            "purpose": PURPOSE,
            "fingerprint": command_fingerprint(command),
        }
    if records["control"]["id"] == records["candidate"]["id"]:
        raise ValueError("Pair member IDs must differ")
    return records


def reserve_pair(path, journal, pair_id, members, best, control, summary, commit):
    if not isinstance(pair_id, str) or not pair_id:
        raise ValueError("A pair ID is required")
    evidence = eligibility(best, control, summary)
    records = records_for(members)
    if pair_id in {r["id"] for r in records.values()}:
        raise ValueError("Reservation journal ID must differ from model run IDs")
    identity = {
        "members": records,
        "evidence": evidence,
        "manifest_sha256": hashlib.sha256(
            Path("outputs/dev-ab.json").read_bytes()
        ).hexdigest(),
    }
    pair_hash = fingerprint(identity)
    journal = Path(journal)

    def reserve(old):
        pairs = old.setdefault("v7_audio_pairs", {})
        rows = (
            [json.loads(line) for line in journal.read_text().splitlines()]
            if journal.exists()
            else []
        )
        prior = [row for row in rows if row["id"] == pair_id]
        if prior and (len(prior) != 1 or prior[0].get("pair_fingerprint") != pair_hash):
            raise ValueError("Journal reservation has different provenance")
        existing = pairs.get(pair_id)
        if existing:
            if existing["identity"] != identity or not prior:
                raise ValueError("Existing pair has different or missing provenance")
            return old
        if (
            old.get("rule_version") != "v7-A"
            or old.get("user_paused")
            or old.get("running_jobs")
            or any(r.get("status") == "active" for r in old.get("reservations", []))
        ):
            raise ValueError("v7 A must be active with a free, unreserved Mac slot")
        if old.get("best", {}).get("id") != best["id"]:
            raise ValueError("Candidate is no longer the current BEST")
        count = old.get("dev_b_uses", 0)
        if type(count) is not int or not 0 <= count < 6:
            raise ValueError("No dev-B budget remains")
        runs = old.setdefault("reserved_runs", {})
        if any(record["id"] in runs for record in records.values()):
            raise ValueError("Historical runs cannot be regrouped or refunded")
        if prior and prior[0].get("budget_before") != count:
            raise ValueError("Interrupted reservation needs budget reconciliation")
        stamp = prior[0]["at"] if prior else now()
        if not prior:
            append_experiment(
                journal,
                {
                    "id": pair_id,
                    "kind": "dev-B-pair-reservation",
                    "partition": "dev-B",
                    "commit": commit,
                    "at": stamp,
                    "decision": "reserved-before-either-run",
                    "reason": "v7 A6: retained BEST gains at least 3 audio points over L5; the full audio pair consumes one use.",
                    "pair_fingerprint": pair_hash,
                    "manifest_sha256": identity["manifest_sha256"],
                    "members": records,
                    "evidence": evidence,
                    "budget_before": count,
                    "budget_after": count + 1,
                },
            )
        old["dev_b_uses"] = count + 1
        pairs[pair_id] = {"identity": identity, "reserved_at": stamp, "charged_uses": 1}
        for role, record in records.items():
            runs[record["id"]] = {
                **{k: v for k, v in record.items() if k != "id"},
                "pair_id": pair_id,
                "pair_role": role,
                "reserved_at": stamp,
            }
        return old

    return update_state(path, reserve)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", default="outputs/autopilot-state.json")
    parser.add_argument("--journal", default="research/lifemate/experiments.jsonl")
    parser.add_argument("--best", default="outputs/BEST.json")
    parser.add_argument("--control-best", required=True)
    parser.add_argument("--pair-id", required=True)
    parser.add_argument("--control-run", required=True)
    parser.add_argument("--candidate-run", required=True)
    args = parser.parse_args()
    state = json.loads(Path(args.state).read_text())
    members = {}
    for role in ("control", "candidate"):
        run_id = getattr(args, role + "_run")
        matches = [q for q in state["queue"] if q["id"] == run_id]
        if len(matches) != 1:
            parser.error("Each member must already have exactly one queue entry")
        members[role] = {"id": run_id, "command": matches[0]["command"]}
    best = json.loads(Path(args.best).read_text())
    result = reserve_pair(
        args.state,
        args.journal,
        args.pair_id,
        members,
        best,
        json.loads(Path(args.control_best).read_text()),
        json.loads(Path(best["evidence"]["audio_summary"]).read_text()),
        subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    )
    print(json.dumps({"pair_id": args.pair_id, "dev_b_uses": result["dev_b_uses"]}))


if __name__ == "__main__":
    main()
