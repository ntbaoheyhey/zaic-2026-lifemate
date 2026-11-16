"""T015 CPU-only full-gold artifacts, preserving exact T011 file prefixes.

Only missing gold rows are materialized from already verified observations.
No model load, new replay, ASR, training or upload is performed or authorized.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from build_trajectories import step_examples
from p11_mmr_quota import MMRQuotaBank
from render_fewshot_training import digest, render_source, verify_paths
from v13_prepare_render_pair import (
    BANK,
    GOLD,
    LENGTHS,
    META,
    MODEL,
    PROOF,
    check_pair,
    check_proof,
    group_original,
    input_contract,
    load,
    text_sha,
)

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json, timestamp

PREFIX = Path("outputs/v13-eng/t011-pairs-01")
REVIEW = Path("outputs/v13-arch/t011-review-01/report.json")
ARMS = ("e5", "mmr")


def index_proofs(records, allowed):
    result = {}
    for record in records:
        sid = record["id"]
        if sid in result or sid not in allowed or "failure" in record:
            raise ValueError("Duplicate, excluded or failed proof source")
        for arm in ARMS:
            rows = record["arms"][arm]
            if not rows or len(rows) != record["gold_calls"] + 1:
                raise ValueError("Incomplete original-gold proof")
            for step, row in enumerate(rows):
                if (
                    type(row["step"]) is not int
                    or row["step"] != step
                    or row["id"] != f"{sid}:{step}"
                    or type(row["terminal"]) is not bool
                    or row["terminal"] != (step == len(rows) - 1)
                ):
                    raise ValueError("Proof steps/finish are not contiguous")
        result[sid] = record["arms"]
    if set(result) != set(allowed):
        raise ValueError("Proof coverage differs from eligible original train")
    return result


def extension_plan(prefixes, proofs, allowed, excluded):
    """Pure identity/hash check; reuse accepted prefix token-boundary proof."""
    groups = {arm: group_original(prefixes[arm], allowed) for arm in ARMS}
    if len(prefixes["e5"]) != len(prefixes["mmr"]):
        raise ValueError("Prefix lengths differ")
    for a, b in zip(prefixes["e5"], prefixes["mmr"], strict=True):
        if set(a) != set(b) or any(
            a[k] != b[k] for k in (*META, "completion", "completion_tokens")
        ):
            raise ValueError("Prefix order/metadata/target changed")
        if a["input_mode"] == "gold":
            for arm, row in (("e5", a), ("mmr", b)):
                sid, step = row["source_id"], row["step"]
                if step >= len(proofs[sid][arm]):
                    raise ValueError("Prefix step absent from proof")
                check_proof(row, proofs[sid][arm][step], excluded)
    missing = []
    for sid in sorted(allowed):
        expected = set(range(len(proofs[sid]["e5"])))
        a = expected - groups["e5"].get((sid, "gold"), {}).keys()
        b = expected - groups["mmr"].get((sid, "gold"), {}).keys()
        if a != b or len(proofs[sid]["e5"]) != len(proofs[sid]["mmr"]):
            raise ValueError("Missing-step membership differs across arms")
        missing.extend((sid, step) for step in sorted(a))
    return missing


def verify_complete(rows, arm, proofs, allowed, excluded):
    groups = group_original(rows, allowed)
    if {sid for sid, mode in groups if mode == "gold"} != set(allowed):
        raise ValueError("Missing complete gold source")
    for sid in sorted(allowed):
        expected = proofs[sid][arm]
        group = groups[sid, "gold"]
        if set(group) != set(range(len(expected))):
            raise ValueError("Missing or additional gold step")
        for step, row in group.items():
            check_proof(row, expected[step], excluded)


def write_artifact(prefix, rows, target):
    """Copy prefix bytes verbatim; refuse overwrite and unterminated prefix."""
    if target.exists():
        raise FileExistsError(target)
    with prefix.open("rb") as stream:
        stream.seek(-1, os.SEEK_END)
        if stream.read(1) != b"\n":
            raise ValueError("Prefix lacks its complete final newline")
    temporary = target.with_suffix(target.suffix + ".tmp")
    with temporary.open("xb") as stream:
        with prefix.open("rb") as old:
            shutil.copyfileobj(old, stream)
        for row in rows:
            stream.write((json.dumps(row, ensure_ascii=False) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())
    # Compare in chunks rather than holding another full prefix in RAM.
    with prefix.open("rb") as old, temporary.open("rb") as new:
        while chunk := old.read(1024 * 1024):
            if new.read(len(chunk)) != chunk:
                raise ValueError("Published prefix bytes changed")
    os.replace(temporary, target)


def prepare(root, output):
    if (
        output.exists()
        or output.is_absolute()
        or not output.resolve().is_relative_to(Path("outputs").resolve())
    ):
        raise ValueError("Use a fresh relative local outputs directory")
    ticket = load("outputs/handoff/v13/tickets/T-015.json")
    prior_ticket = load("outputs/handoff/v13/tickets/T-011.json")
    if (
        ticket["stage"] not in {"approved", "running"}
        or ticket["decided_by"] != "ARCH"
        or prior_ticket["stage"] != "decided"
        or not prior_ticket["decision"].startswith("KEEP")
    ):
        raise ValueError("ARCH T015 approval and accepted T011 prefix required")
    allowed, excluded, _, pins = input_contract(root)
    prior, review = load(PREFIX / "report.json"), load(REVIEW)
    if (
        len(allowed) != 911
        or len(excluded) != 170
        or not prior["passed"]
        or not review["passed"]
        or digest(PREFIX / "report.json") != review["report_sha256"]
        or not prior["ordered_metadata_targets_and_token_ids_exact"]
        or prior["journal_sha256"] != digest(PREFIX / "journal.jsonl")
    ):
        raise ValueError("Accepted prefix proof changed")
    prefix_paths = {arm: PREFIX / (arm + ".jsonl") for arm in ARMS}
    for arm, path in prefix_paths.items():
        if (
            digest(path) != prior["arms"][arm]["sha256"]
            or digest(path) != review["artifact_sha256"][arm]
        ):
            raise ValueError("Accepted prefix artifact changed")
    extra_pins = [
        *prefix_paths.values(),
        PREFIX / "report.json",
        PREFIX / "journal.jsonl",
        REVIEW,
        Path(__file__),
    ]
    pins.update({str(p): digest(p) for p in extra_pins})
    prefixes = {arm: read_jsonl(path) for arm, path in prefix_paths.items()}
    proofs = index_proofs(read_jsonl(PROOF / "journal.jsonl"), allowed)
    missing = extension_plan(prefixes, proofs, allowed, excluded)
    if len(prefixes["e5"]) != 2450 or len(missing) != 619:
        raise ValueError("Require exact2450prefix plus619missing gold steps")
    wanted = defaultdict(set)
    for sid, step in missing:
        wanted[sid].add(step)
    raw = {
        r["id"]: r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in wanted
    }
    replay = {r["id"]: r for r in read_jsonl(GOLD) if r["id"] in wanted}
    if set(raw) != set(wanted) or set(replay) != set(wanted):
        raise ValueError("Missing cached original trajectory")
    banks = {"e5": FewShotBank(BANK), "mmr": MMRQuotaBank(BANK)}
    if (
        any(excluded & {r["id"] for r in bank.examples} for bank in banks.values())
        or banks["mmr"].pin["mmr_lambda"] != 0.7
        or banks["mmr"].pin["quota_max_empty"] != 1
    ):
        raise ValueError("Demonstration partition/policy changed")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL, local_files_only=True, trust_remote_code=False
    )
    catalog = tools_from_catalog(root, "train")
    output.mkdir(parents=True)
    atomic_json(
        output / "plan.json",
        {
            "ticket": "T-015",
            "created_at": timestamp(),
            "input_sha256": pins,
            "prefix_pairs": 2450,
            "append_order": missing,
            "source_ids": sorted(allowed),
            "excluded_ids": sorted(excluded),
            "bank_pins": {arm: bank.pin for arm, bank in banks.items()},
            "context": 16384,
            "reserve": 256,
            "training_authorized": False,
            "local_only": True,
        },
    )
    state = {
        "ticket": "T-015",
        "status": "running",
        "sources_complete": 0,
        "pairs_materialized": 0,
        "plan_sha256": digest(output / "plan.json"),
    }
    atomic_json(output / "run.json", state)
    extension = {arm: {} for arm in ARMS}
    try:
        with (output / "journal.jsonl").open("x") as journal:
            for sid, steps in wanted.items():
                trajectory = replay[sid]
                if (
                    trajectory["item"] != make_input(raw[sid], "train")
                    or [s["action"] for s in trajectory["steps"]]
                    != raw[sid]["label"]["tool_calls"]
                ):
                    raise ValueError("Cached original trajectory input/targets changed")
                baseline = {
                    row["step"]: row
                    for row in step_examples(trajectory, catalog, "native", tokenizer)
                    if row["step"] in steps
                }
                for row in baseline.values():
                    row["input_mode"] = "gold"
                if set(baseline) != steps:
                    raise ValueError("Missing gold step from cached trajectory")
                rendered = {
                    arm: {
                        row["step"]: (row, selection)
                        for row, selection in render_source(
                            trajectory, catalog, tokenizer, bank, "gold", baseline
                        )
                    }
                    for arm, bank in banks.items()
                }
                if any(set(rows) != steps for rows in rendered.values()):
                    raise ValueError("Renderer omitted or added a gold step")
                for step in sorted(steps):
                    e5, mmr = (rendered[arm][step][0] for arm in ARMS)
                    check_pair(e5, e5, mmr, tokenizer)
                    record = {k: e5[k] for k in META} | {"arms": {}}
                    for arm in ARMS:
                        row, selection = rendered[arm][step]
                        proof = proofs[sid][arm][step]
                        check_proof(row, proof, excluded)
                        if selection["source_ids"] != proof["demonstration_sources"]:
                            raise ValueError("T009 demonstration identities differ")
                        extension[arm][sid, step] = row
                        record["arms"][arm] = {k: row[k] for k in LENGTHS} | {
                            "prompt_sha256": text_sha(row["prompt"]),
                            "completion_sha256": text_sha(row["completion"]),
                            "demonstration_sources": selection["source_ids"],
                        }
                    journal.write(json.dumps(record) + "\n")
                    state["pairs_materialized"] += 1
                journal.flush()
                state["sources_complete"] += 1
                atomic_json(output / "run.json", state)
                if state["sources_complete"] % 25 == 0:
                    print(json.dumps(state), flush=True)
        verify_paths(pins)
        reports = {}
        for arm in ARMS:
            if set(extension[arm]) != set(missing):
                raise ValueError(
                    "Materialized membership differs from frozen append order"
                )
            appended = [extension[arm][key] for key in missing]
            rows = prefixes[arm] + appended
            verify_complete(rows, arm, proofs, allowed, excluded)
            modes = dict(Counter(row["input_mode"] for row in rows))
            terminals = dict(
                Counter(row["input_mode"] for row in rows if row["terminal"])
            )
            if (
                modes != {"gold": 2891, "asr": 178}
                or terminals != {"gold": 911, "asr": 119}
                or sum(row["completion_tokens"] for row in rows) != 84915
            ):
                raise ValueError("Complete-gold counts/targets changed")
            path = output / (arm + ".jsonl")
            write_artifact(prefix_paths[arm], appended, path)
            reports[arm] = {
                "path": str(path),
                "sha256": digest(path),
                "pairs": len(rows),
                "sources": len({row["source_id"] for row in rows}),
                "mode_counts": modes,
                "terminal_counts": terminals,
                "target_tokens": 84915,
                "max_prompt_tokens": max(row["prompt_tokens"] for row in rows),
                "max_target_tokens": max(row["completion_tokens"] for row in rows),
                "prefix_bytes": prefix_paths[arm].stat().st_size,
                "prefix_sha256": digest(prefix_paths[arm]),
                "minimum_context_margin": min(
                    16384 - 256 - row["prompt_tokens"] for row in rows
                ),
            }
        result = {
            "ticket": "T-015",
            "time": timestamp(),
            "passed": True,
            "arms": reports,
            "prefix_rows_unchanged": 2450,
            "asr_rows_unchanged": 178,
            "gold_rows_match_T009": 2891,
            "appended_gold_rows": len(missing),
            "new_sources": len(
                set(wanted) - {row["source_id"] for row in prefixes["e5"]}
            ),
            "existing_incomplete_sources": len(
                set(wanted) & {row["source_id"] for row in prefixes["e5"]}
            ),
            "target_token_proof": {
                "accepted_T011_prefix_rows": 2450,
                "new_rows_retokenized": 619,
            },
            "journal_sha256": digest(output / "journal.jsonl"),
            "plan_sha256": state["plan_sha256"],
            "training_started": False,
            "model_weights_loaded": False,
            "new_replays": 0,
            "limitations": [
                "Local labeled artifacts only; no model-quality, training-memory or optimizer-exposure conclusion"
            ],
        }
        atomic_json(output / "report.json", result)
        state.update(status="complete", finished_at=timestamp())
        atomic_json(output / "run.json", state)
        return result
    except Exception as exc:
        state.update(
            status="failed",
            error_type=type(exc).__name__,
            error=str(exc),
            finished_at=timestamp(),
        )
        atomic_json(output / "run.json", state)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.root, args.output)
    print(json.dumps({k: result[k] for k in ("passed", "arms")}))
