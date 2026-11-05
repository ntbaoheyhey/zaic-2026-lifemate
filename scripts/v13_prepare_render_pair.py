"""T011 local CPU artifacts with exact historical pair membership and targets.

Reuses T009's gold E5 proof, materializes its MMR prefixes, and reconstructs
the original real-ASR prefixes for both selectors. Never completes partial
trajectories, drops rows, loads weights, transcribes audio or uploads labels.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from build_trajectories import step_examples
from completion_dataset import RawCompletionDataset
from p11_mmr_quota import MMRQuotaBank
from render_fewshot_training import digest, render_source, verify_paths

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBank
from lifemate.run_io import atomic_json, timestamp

ORIGINAL = Path("outputs/kaggle/v6-ft-main-epoch-01/dataset/train.jsonl")
ORIGINAL_SHA = "1c6ec8626d30c7a6b9116b1b6760fd5d440a70deea678e40d1e41331f361601c"
GOLD = Path("outputs/p4-g3-gold-01/replay.jsonl")
ASR = Path("outputs/p4-train-asr-01/checkpoint.json")
OLD_REPORT = Path("outputs/e5-training-bundle-v4-01/report.json")
PROOF = Path("outputs/v13-arch/t009-fit-01")
MODEL = Path("models/v10-d-main-4bit")
BANK = Path("outputs/e5-fewshot-bank-v4-02")
META = ("id", "source_id", "step", "terminal", "controller", "input_mode")
LENGTHS = ("prompt_tokens", "completion_tokens", "total_tokens")


def load(path):
    return json.loads(Path(path).read_text())


def text_sha(value):
    import hashlib

    return hashlib.sha256(value.encode()).hexdigest()


def group_original(rows, allowed):
    """Keep every original row, including sources with no surviving finish row."""
    groups, ids = defaultdict(dict), set()
    for row in rows:
        sid, mode, step = row["source_id"], row["input_mode"], row["step"]
        if (
            sid not in allowed
            or mode not in {"gold", "asr"}
            or row["controller"] != "native"
            or type(step) is not int
            or step < 0
            or type(row["terminal"]) is not bool
            or row["id"] in ids
            or step in groups[sid, mode]
        ):
            raise ValueError("Invalid or duplicate original pair identity")
        expected_id = f"{sid}:{step}" + (":asr" if mode == "asr" else "")
        if row["id"] != expected_id:
            raise ValueError("Ambiguous historical source/mode/step ID")
        ids.add(row["id"])
        groups[sid, mode][step] = row
    return groups


def check_proof(pair, proof, excluded):
    """Bind a materialized gold prefix to the independently reviewed T009 row."""
    for key in ("id", "step", "terminal", *LENGTHS):
        if pair[key] != proof[key]:
            raise ValueError("T009 gold metadata differs")
    for key in ("prompt", "completion"):
        if text_sha(pair[key]) != proof[key + "_sha256"]:
            raise ValueError("T009 gold bytes differ")
    sources = set(proof["demonstration_sources"])
    if pair["source_id"] in sources or sources & excluded:
        raise ValueError("T009 demonstration source leak")


def check_pair(old, e5, mmr, tokenizer):
    if old != e5:
        raise ValueError("E5 differs from an original training row")
    if set(old) != set(mmr) or any(old[k] != mmr[k] for k in META):
        raise ValueError("Paired row metadata differs")
    if old["completion"] != mmr["completion"]:
        raise ValueError("Paired supervised target bytes differ")
    targets = []
    for row in (e5, mmr):
        if row["prompt_tokens"] + 256 > 16384 or row["completion_tokens"] > 256:
            raise ValueError("Context reserve or complete target exceeds limit")
        dataset = RawCompletionDataset([row], tokenizer, {row["source_id"]}, 16384)
        if len(dataset) != 1 or dataset.dropped_long:
            raise ValueError("Never silently drop a historical pair")
        tokens, offset = dataset.process(row)
        targets.append(tokens[offset:])
    if targets[0] != targets[1]:
        raise ValueError("Paired target token IDs differ")


def input_contract(root):
    old, proof, plan = (
        load(OLD_REPORT),
        load(PROOF / "independent-review.json"),
        load(PROOF / "plan.json"),
    )
    if (
        digest(ORIGINAL) != ORIGINAL_SHA
        or proof["original_main_training_sha256"] != ORIGINAL_SHA
        or proof["old_gold_pair_parity"] != 2272
        or proof["journal_sha256"] != digest(PROOF / "journal.jsonl")
        or not proof["historical8072_gold_membership_exact"]
        or not proof["all911_target_parity"]
    ):
        raise ValueError(
            "Missing historical identity or independently reviewed gold proof"
        )
    plan_pins = {
        str(root / Path(path).relative_to("data"))
        if Path(path).is_relative_to("data")
        else path: expected
        for path, expected in plan["input_sha256"].items()
    }
    verify_paths(plan_pins)
    for path in (
        GOLD,
        ASR,
        Path("outputs/splits.json"),
        Path("outputs/p4-training-partition-01/manifest.json"),
    ):
        if digest(path) != old["input_sha256"][str(path)]:
            raise ValueError("Original train/replay/ASR provenance changed")
    split = load("outputs/splits.json")
    partition = load("outputs/p4-training-partition-01/manifest.json")
    heldout = load("outputs/v8-r-agent-heldout-150-01/manifest.json")
    excluded = set(heldout["ids"]) | set(partition["partitions"]["train-heldout"])
    allowed = set(partition["partitions"]["train"]) - excluded
    if (
        not allowed <= set(split["partitions"]["train"])
        or digest(root / "train/train.jsonl") != split["dataset_sha256"]
    ):
        raise ValueError("Original training partition changed")
    checkpoint = load(ASR)
    if checkpoint["status"] != "complete":
        raise ValueError("Original real-ASR checkpoint is incomplete")
    transcripts = {r["audio"]: r["text"] for r in checkpoint["records"]}
    if len(transcripts) != len(checkpoint["records"]):
        raise ValueError("Ambiguous original ASR audio identity")
    paths = [
        ORIGINAL,
        GOLD,
        ASR,
        OLD_REPORT,
        PROOF / "plan.json",
        PROOF / "journal.jsonl",
        PROOF / "independent-review.json",
        root / "train/train.jsonl",
        root / "train/train_tools_catalog.json",
        Path("outputs/v8-r-agent-heldout-150-01/manifest.json"),
    ]
    paths += list(Path("src/lifemate").glob("*.py"))
    paths += [
        Path("scripts") / name
        for name in (
            "v13_prepare_render_pair.py",
            "build_trajectories.py",
            "render_fewshot_training.py",
            "completion_dataset.py",
            "p11_mmr_quota.py",
            "l10_dynamic_fewshot.py",
        )
    ]
    frozen = load("outputs/v13-eng/t005-pilot-01/plan.json")["source_sha256"]
    frozen_root = Path("outputs/v13-eng/t005-pilot-01/code")
    for path in paths:
        if (
            path.parts[0] in {"src", "scripts"}
            and path.name != "v13_prepare_render_pair.py"
            and digest(path) != frozen[str(frozen_root / path)]
        ):
            raise ValueError("Shared renderer differs from the T009 source snapshot")
    pins = {str(p): digest(p) for p in paths}
    pins.update(plan_pins)
    return allowed, excluded, transcripts, pins


def prepare(root, output):
    if (
        output.exists()
        or output.is_absolute()
        or not output.resolve().is_relative_to(Path("outputs").resolve())
    ):
        raise ValueError("Use a fresh relative local outputs directory")
    ticket = load("outputs/handoff/v13/tickets/T-011.json")
    if ticket["stage"] not in {"approved", "running"} or ticket["decided_by"] != "ARCH":
        raise ValueError("T011 approval required")
    allowed, excluded, transcripts, pins = input_contract(root)
    rows = read_jsonl(ORIGINAL)
    groups = group_original(rows, allowed)
    if (
        len(rows) != 2450
        or len({r["source_id"] for r in rows}) != 803
        or Counter(r["input_mode"] for r in rows) != {"gold": 2272, "asr": 178}
    ):
        raise ValueError("Exact original2450/803 cohort required")
    raw = {
        r["id"]: r for r in read_jsonl(root / "train/train.jsonl") if r["id"] in allowed
    }
    replay = {r["id"]: r for r in read_jsonl(GOLD) if r["id"] in allowed}
    proofs = {r["id"]: r["arms"] for r in read_jsonl(PROOF / "journal.jsonl")}
    banks = {"e5": FewShotBank(BANK), "mmr": MMRQuotaBank(BANK)}
    if any(excluded & {r["id"] for r in b.examples} for b in banks.values()):
        raise ValueError("Heldout source leaked into demonstration bank")
    if (
        banks["mmr"].pin["mmr_lambda"] != 0.7
        or banks["mmr"].pin["quota_max_empty"] != 1
    ):
        raise ValueError("Retained MMR policy changed")
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL, local_files_only=True, trust_remote_code=False
    )
    catalog = tools_from_catalog(root, "train")
    output.mkdir(parents=True)
    atomic_json(
        output / "plan.json",
        {
            "ticket": "T-011",
            "created_at": timestamp(),
            "input_sha256": pins,
            "bank_pins": {k: b.pin for k, b in banks.items()},
            "pairs": 2450,
            "sources": 803,
            "context": 16384,
            "reserve": 256,
            "local_only": True,
            "training_authorized": False,
        },
    )
    state = {
        "ticket": "T-011",
        "status": "running",
        "groups_complete": 0,
        "pairs_complete": 0,
        "plan_sha256": digest(output / "plan.json"),
    }
    atomic_json(output / "run.json", state)
    artifacts = {"e5": {}, "mmr": {}}
    try:
        with (output / "journal.jsonl").open("x") as journal:
            for (sid, mode), wanted in groups.items():
                trajectory = copy.deepcopy(replay[sid])
                if (
                    trajectory["item"] != make_input(raw[sid], "train")
                    or [s["action"] for s in trajectory["steps"]]
                    != raw[sid]["label"]["tool_calls"]
                ):
                    raise ValueError("Original replay input/targets differ")
                if mode == "asr":
                    trajectory["item"] = make_input(raw[sid], "train", transcripts)
                baseline = {
                    r["step"]: r
                    for r in step_examples(trajectory, catalog, "native", tokenizer)
                    if r["step"] in wanted
                }
                if set(baseline) != set(wanted):
                    raise ValueError("Historical step missing from original replay")
                for step, base in baseline.items():
                    base["id"] = wanted[step]["id"]
                    base["input_mode"] = mode
                    if any(base[k] != wanted[step][k] for k in META):
                        raise ValueError(
                            "Original step metadata cannot be reconstructed"
                        )
                results = {}
                for arm, bank in banks.items():
                    if mode == "gold" and arm == "e5":
                        results[arm] = {
                            s: (
                                r,
                                {
                                    "source_ids": proofs[sid][arm][s][
                                        "demonstration_sources"
                                    ]
                                },
                            )
                            for s, r in wanted.items()
                        }
                    else:
                        results[arm] = {
                            r["step"]: (r, selection)
                            for r, selection in render_source(
                                trajectory, catalog, tokenizer, bank, mode, baseline
                            )
                        }
                    if set(results[arm]) != set(wanted):
                        raise ValueError("Renderer dropped or added historical steps")
                for step, old in wanted.items():
                    pair = {arm: results[arm][step][0] for arm in banks}
                    check_pair(old, pair["e5"], pair["mmr"], tokenizer)
                    record = {k: old[k] for k in META}
                    record["arms"] = {}
                    for arm in banks:
                        r, selection = results[arm][step]
                        if sid in selection["source_ids"] or excluded & set(
                            selection["source_ids"]
                        ):
                            raise ValueError("Demonstration source leak")
                        if mode == "gold":
                            check_proof(r, proofs[sid][arm][step], excluded)
                            if (
                                selection["source_ids"]
                                != proofs[sid][arm][step]["demonstration_sources"]
                            ):
                                raise ValueError(
                                    "T009 selected demonstration identities differ"
                                )
                        record["arms"][arm] = {
                            **{k: r[k] for k in LENGTHS},
                            "prompt_sha256": text_sha(r["prompt"]),
                            "completion_sha256": text_sha(r["completion"]),
                            "demonstration_sources": selection["source_ids"],
                        }
                        artifacts[arm][r["id"]] = r
                    journal.write(json.dumps(record) + "\n")
                    state["pairs_complete"] += 1
                journal.flush()
                state["groups_complete"] += 1
                atomic_json(output / "run.json", state)
                if state["groups_complete"] % 50 == 0:
                    print(json.dumps(state), flush=True)
        verify_paths(pins)
        reports = {}
        for arm, index in artifacts.items():
            ordered = [index[r["id"]] for r in rows]
            if len(index) != len(rows):
                raise ValueError("Output identity differs from historical order")
            path = output / (arm + ".jsonl")
            temporary = path.with_suffix(".tmp")
            temporary.write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered)
            )
            os.replace(temporary, path)
            reports[arm] = {
                "path": str(path),
                "sha256": digest(path),
                "pairs": len(ordered),
                "sources": len({r["source_id"] for r in ordered}),
                "max_prompt_tokens": max(r["prompt_tokens"] for r in ordered),
                "max_target_tokens": max(r["completion_tokens"] for r in ordered),
                "target_tokens": sum(r["completion_tokens"] for r in ordered),
                "minimum_context_margin": min(
                    16384 - 256 - r["prompt_tokens"] for r in ordered
                ),
            }
        report = {
            "ticket": "T-011",
            "time": timestamp(),
            "passed": True,
            "arms": reports,
            "mode_counts": dict(Counter(r["input_mode"] for r in rows)),
            "terminal_counts": dict(
                Counter(r["input_mode"] for r in rows if r["terminal"])
            ),
            "changed_prompts": sum(
                artifacts["mmr"][r["id"]]["prompt"] != r["prompt"] for r in rows
            ),
            "e5_gold_proof_reused": 2272,
            "asr_e5_prefixes_reconstructed": 178,
            "ordered_metadata_targets_and_token_ids_exact": True,
            "journal_sha256": digest(output / "journal.jsonl"),
            "plan_sha256": state["plan_sha256"],
            "training_started": False,
            "model_weights_loaded": False,
            "limitations": [
                "Original partial trajectories intentionally retained; not the911full-coverage corpus",
                "No optimizer, model quality or training-memory claim; labeled artifacts stay local",
            ],
        }
        atomic_json(output / "report.json", report)
        state.update(status="complete", finished_at=timestamp())
        atomic_json(output / "run.json", state)
        return report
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
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.root, args.output)
    print(json.dumps({k: result[k] for k in ("passed", "arms", "changed_prompts")}))
