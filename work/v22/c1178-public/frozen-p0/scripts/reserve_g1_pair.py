"""Reserve the v3 G1 baseline/candidate dev-B pair as one use before either run."""

import argparse
import hashlib
import json
from pathlib import Path

from autopilot_state import now, update_state


def command_fingerprint(command):
    """Match launch_job's identity; changed code/command cannot reuse a member."""
    sources = {
        str(f): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(Path("src/lifemate").glob("*.py"))
    }
    sources.update(
        {
            value: hashlib.sha256(Path(value).read_bytes()).hexdigest()
            for value in command
            if value.endswith(".py") and Path(value).is_file()
        }
    )
    identity = {"cmd": [x for x in command if x != "--resume"], "source": sources}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def reserve_pair(path, pair_id, members):
    """Pre-reserve exactly two identities; preserve every historical charge.

    launch_job subsequently sees matching reserved_runs, so neither launch is
    charged again. Failed or unused pair members never refund the reservation.
    """
    if not isinstance(pair_id, str) or not pair_id:
        raise ValueError("A nonempty pair ID is required")
    if set(members) != {"control", "candidate"}:
        raise ValueError("G1 requires exactly control and candidate")
    records = {}
    for role, member in members.items():
        if set(member) != {"id", "command"} or not member["id"]:
            raise ValueError("Each member requires ID and exact command")
        command = member["command"]
        if (
            not isinstance(command, list)
            or not command
            or not all(isinstance(x, str) for x in command)
        ):
            raise ValueError("Member command must be a nonempty string list")
        records[role] = {
            "id": member["id"],
            "partition": "dev-B",
            "purpose": "g1-confirmation",
            "fingerprint": command_fingerprint(command),
        }
    if records["control"]["id"] == records["candidate"]["id"]:
        raise ValueError("Pair member IDs must differ")

    def reserve(old):
        pairs = old.setdefault("g1_pairs", {})
        if pair_id in pairs:
            if pairs[pair_id]["members"] != records:
                raise ValueError("G1 pair already reserved with different provenance")
            return old
        if old.get("rule_version") != "v3" or old.get("pending_gate") != "G1":
            raise ValueError("Pair accounting is only authorized for v3 G1")
        runs = old.setdefault("reserved_runs", {})
        if any(r["id"] in runs for r in records.values()):
            raise ValueError("Existing reservations cannot be regrouped or refunded")
        old["dev_b_uses"] = old.get("dev_b_uses", 0) + 1
        stamp = now()
        pairs[pair_id] = {"members": records, "reserved_at": stamp, "charged_uses": 1}
        for role, record in records.items():
            runs[record["id"]] = {k: v for k, v in record.items() if k != "id"}
            runs[record["id"]].update(
                pair_id=pair_id, pair_role=role, reserved_at=stamp
            )
        return old

    return update_state(path, reserve)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", default="outputs/autopilot-state.json")
    parser.add_argument("--plan", required=True, help="JSON with pair_id and members")
    args = parser.parse_args()
    plan = json.loads(Path(args.plan).read_text())
    result = reserve_pair(args.state, plan["pair_id"], plan["members"])
    print(json.dumps({"pair_id": plan["pair_id"], "dev_b_uses": result["dev_b_uses"]}))


if __name__ == "__main__":
    main()
