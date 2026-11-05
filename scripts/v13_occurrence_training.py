"""T028 source-bound occurrence adapter; CPU preparation grants no model launch.

Original assistant IDs remain in RawCompletionDataset. Slot IDs exist only in
planner metadata. Repeated occurrences reference the same validated token tuple.
The accepted loader, arithmetic and strict observer are imported unchanged.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

from autopilot_state import atomic_write
from completion_dataset import RawCompletionDataset
from multi_epoch_plan import restore_plan
from train_lora_cuda import digest
from v13_coverage_slots import canonical, index_corpus, paired_slots
from v13_cuda_readiness import canonical_tokenizer, value_sha
from v13_train_paired import execute_training, member, read_json, verify_bundle

ARMS = ("repeat-control", "complete-coverage")
PARENT_SHA = "67605b41fbe800729cdafe7e036bac7bc2c5ef0ede1d58a864e9633e12218446"
SLOTS_SHA = "9107fa9896a92b9351476c1e8eb453522c4c4e05dee60e9d78a2ab42c8129bd3"


def require_approval(approval, manifest_sha, arm):
    if not (
        approval.get("approved_by") == "ARCH"
        and approval.get("scope") == "t028-occurrence-training"
        and approval.get("manifest_sha256") == manifest_sha
        and approval.get("launch_approved") is True
        and approval.get("target_route_approved") is True
        and approval.get("numerical_readiness_passed") is True
        and approval.get("readiness_tokens") == 12000
        and arm in approval.get("arms", [])
    ):
        raise ValueError("Exact T028 launch, TRAIN route and 12000 readiness required")


def proof_index(journal):
    proofs = {}
    for proof in journal:
        if proof["arm"] != "e5":
            continue
        if proof["id"] in proofs:
            raise ValueError("Duplicate original token proof")
        proofs[proof["id"]] = proof
    return proofs


def resolve_rows(path, expected_sha, slots, eligible):
    """Read immutable byte references once, retaining original row identities."""
    if digest(path) != expected_sha:
        raise ValueError("Original corpus pin differs")
    rows, references = {}, {}
    with Path(path).open("rb") as stream:
        for slot in slots:
            ident = slot["row_id"]
            ref = {
                k: v
                for k, v in slot.items()
                if k not in {"slot", "id", "occurrence", "corpus"}
            }
            if ident in rows:
                if references[ident] != ref:
                    raise ValueError("Repeated original reference differs")
                continue
            if any(
                type(slot[k]) is not int or slot[k] < 0
                for k in ["byte_offset", "byte_length", "row"]
            ):
                raise ValueError("Invalid byte reference")
            stream.seek(slot["byte_offset"])
            raw = stream.read(slot["byte_length"])
            if hashlib.sha256(raw).hexdigest() != slot["row_sha256"]:
                raise ValueError("Original byte reference differs")
            row = json.loads(raw)
            actual = {
                "row_id": row["id"],
                "source_id": row["source_id"],
                "input_mode": row["input_mode"],
                "terminal": row["terminal"],
                "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
                "completion_sha256": hashlib.sha256(
                    row["completion"].encode()
                ).hexdigest(),
                **{
                    k: row[k]
                    for k in ["prompt_tokens", "completion_tokens", "total_tokens"]
                },
            }
            if any(slot[k] != v for k, v in actual.items()):
                raise ValueError("Original row/source/content identity differs")
            if (
                row["source_id"] not in eligible
                or row["source_id"] in slot["demonstration_sources"]
                or not set(slot["demonstration_sources"]) <= set(eligible)
            ):
                raise ValueError("Excluded source or demonstration leak")
            rows[ident], references[ident] = row, ref
    if digest(path) != expected_sha:
        raise ValueError("Original corpus changed while resolving")
    return rows


def prepare_occurrences(rows, slots, plan, tokenizer, eligible, proofs):
    """Retokenize unique original rows, then expand references without relabeling."""
    if [s["id"] for s in slots] != list(plan.example_ids) or [
        s["source_id"] for s in slots
    ] != list(plan.source_ids):
        raise ValueError("Ordered occurrence plan differs")
    if [s["slot"] for s in slots] != list(range(len(slots))) or len(
        {s["occurrence"] for s in slots}
    ) != len(slots):
        raise ValueError("Missing or duplicate occurrence")
    if set(rows) != {s["row_id"] for s in slots} or not set(rows) <= set(proofs):
        raise ValueError("Original membership or token proof differs")
    dataset = RawCompletionDataset(list(rows.values()), tokenizer, eligible, 16384)
    if dataset.dropped_long or len(dataset) != len(rows):
        raise ValueError("Dropping original rows is forbidden")
    tokenized = {}
    for ident, row in rows.items():
        if ident != row["id"]:
            raise ValueError("Original identity was relabeled")
        tokens, offset = dataset.process(row)
        actual = {
            "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
            "completion_sha256": hashlib.sha256(row["completion"].encode()).hexdigest(),
            "tokens_sha256": value_sha(tokens),
            "prompt_ids_sha256": value_sha(tokens[:offset]),
            "completion_ids_sha256": value_sha(tokens[offset:]),
            "offset": offset,
            "length": len(tokens),
        }
        proof = proofs[ident]
        if proof.get("source_id", row["source_id"]) != row["source_id"] or any(
            proof[k] != v for k, v in actual.items()
        ):
            raise ValueError("Original complete token/offset proof differs")
        if row["source_id"] in proof["demonstration_sources"] or not set(
            proof["demonstration_sources"]
        ) <= set(eligible):
            raise ValueError("Token proof demonstration leak")
        tokenized[ident] = (tokens, offset)
    for slot in slots:
        row, proof = rows[slot["row_id"]], proofs[slot["row_id"]]
        if (
            row["source_id"] != slot["source_id"]
            or slot["demonstration_sources"] != proof["demonstration_sources"]
        ):
            raise ValueError("Occurrence source or demonstration differs")
        if slot["occurrence"] not in {"original:" + row["id"], "repeat:" + row["id"]}:
            raise ValueError("Occurrence lost original identity")
    return [tokenized[s["row_id"]] for s in slots]


def configuration(parent, stats, slots_sha):
    config = copy.deepcopy(parent)
    config["data"] = {
        "rows": stats["slots"],
        "sources": stats["sources"],
        "targets": stats["target_tokens"],
        "occurrence_sha256": slots_sha,
    }
    config["final_checkpoint_attempt"] = 384
    config["selection"] = "fixed final384 only, no early stopping or sweep"
    config["observer"]["checkpoints"] = [0, 384]
    return config


def verify_local(root, expected_sha, workspace):
    """Validate source, byte, token-proof and exact archived planner boundaries."""
    root, workspace = Path(root), Path(workspace)
    if digest(root / "manifest.json") != expected_sha:
        raise ValueError("Occurrence manifest pin differs")
    m = read_json(root / "manifest.json")
    actual = {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and not (p.suffix == ".pyc" and p.parent.name == "__pycache__")
    }
    if m["ticket"] != "T-028" or actual != set(m["files"]) | {"manifest.json"}:
        raise ValueError("Occurrence bundle inventory differs")
    for name, sha in m["files"].items():
        if digest(member(root, name)) != sha:
            raise ValueError("Occurrence bundle file differs: " + name)
    for name, sha in m["references"].items():
        if digest(member(workspace, name)) != sha:
            raise ValueError("Original external reference differs: " + name)
    parent = member(workspace, m["parent"])
    pm = verify_bundle(parent, PARENT_SHA)
    source_names = {n for n in pm["files"] if n.startswith(("scripts/", "src/"))}
    for name in source_names:
        if m["files"].get(name) != pm["files"][name]:
            raise ValueError("Inherited loader/core/observer source differs")
    slotroot = member(workspace, m["slots"])
    if digest(slotroot / "manifest.json") != SLOTS_SHA:
        raise ValueError("Accepted occurrence slots differ")
    sm = read_json(slotroot / "manifest.json")
    for name, sha in sm["files"].items():
        if digest(member(slotroot, name)) != sha:
            raise ValueError("Accepted slot member differs")
    split = read_json(slotroot / "eligible-sources.json")
    eligible, excluded = set(split["ids"]), set(split["excluded_ids"])
    if len(eligible) != 911 or len(excluded) != 170 or eligible & excluded:
        raise ValueError("Locked training partition differs")
    proofs = proof_index(
        [
            json.loads(line)
            for name in m["proofs"]
            for line in member(workspace, name).read_text().splitlines()
        ]
    )
    if len(proofs) != 3069:
        raise ValueError("Complete original token evidence required")
    shortproofs = {
        ident: {
            "prompt_sha256": p["prompt_sha256"],
            "completion_sha256": p["completion_sha256"],
            "prompt_tokens": p["offset"],
            "completion_tokens": p["length"] - p["offset"],
            "total_tokens": p["length"],
            "demonstration_sources": p["demonstration_sources"],
        }
        for ident, p in proofs.items()
    }
    fullpath = member(workspace, sm["corpora"]["complete"]["path"])
    oldpath = member(workspace, sm["corpora"]["historical"]["path"])
    fullindex = index_corpus(fullpath, eligible, shortproofs)
    oldindex = index_corpus(
        oldpath,
        eligible,
        {r["row_id"]: shortproofs[r["row_id"]] for r in fullindex[:2450]},
    )
    if (
        len(oldindex) != 2450
        or len(fullindex) != 3069
        or sum(r["input_mode"] == "asr" for r in oldindex) != 178
    ):
        raise ValueError("Original prefix or ASR membership differs")
    # The old2450 archive used a richer proof object than T015; retain its accepted
    # proof hashes while independently checking all token/text/source fields here.
    expected, _ = paired_slots(oldindex, fullindex, 619, eligible)
    result = {}
    base = read_json(parent / "plans/e5-sequence-config.json")
    for arm in ARMS:
        slots = read_json(slotroot / (arm + "-slots.json"))
        clean = lambda records: [
            {k: v for k, v in r.items() if k != "proof_sha256"} for r in records
        ]
        if clean(slots) != clean(expected[arm]):
            raise ValueError(
                "Registered original/repeated occurrence selection differs"
            )
        plan = restore_plan(read_json(slotroot / (arm + "-plan.json")))
        if (
            plan.epochs,
            plan.accumulation,
            plan.seed,
            plan.peak_lr,
            plan.total_groups,
        ) != (1, 8, 2026, 1e-4, 384) or dict(plan.pins)["data"] != hashlib.sha256(
            canonical(slots).encode()
        ).hexdigest():
            raise ValueError("Accepted slot plan differs")
        config = read_json(root / (arm + "-config.json"))
        if config != configuration(
            base, sm["arms"][arm], sm["files"][arm + "-slots.json"]
        ):
            raise ValueError("Occurrence numerical recipe differs")
        corpus = sm["corpora"]["historical" if arm == "repeat-control" else "complete"]
        rows = resolve_rows(
            member(workspace, corpus["path"]), corpus["sha256"], slots, eligible
        )
        result[arm] = (config, plan, slots, rows)
    a, b = [v[1] for v in result.values()]
    if (a.example_ids, a.orders) != (b.example_ids, b.orders) or len(
        a.orders[0][-5:]
    ) != 5:
        raise ValueError("Paired order differs")
    return m, result, eligible, proofs


def verify_imports(root, manifest):
    for name, module in list(sys.modules.items()):
        source = "scripts/" + name + ".py"
        if (
            source in manifest["files"]
            and Path(module.__file__).resolve() != member(root, source).resolve()
        ):
            raise ValueError("Imported source escaped occurrence bundle: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--manifest-sha", required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--arm", choices=ARMS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--structural-only", action="store_true")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()
    # Fail before corpus/tokenizer/model discovery or dependency installation.
    if not args.structural_only:
        require_approval(
            read_json(args.approval) if args.approval else {},
            args.manifest_sha,
            args.arm,
        )
    manifest, arms, eligible, proofs = verify_local(
        args.bundle, args.manifest_sha, args.workspace
    )
    if (
        Path(__file__).resolve()
        != member(args.bundle, "scripts/v13_occurrence_training.py").resolve()
    ):
        raise ValueError("Execute only the frozen occurrence entry point")
    verify_imports(args.bundle, manifest)
    config, plan, slots, rows = arms[args.arm]
    if args.output.exists():
        raise FileExistsError(args.output)
    provenance = {
        "manifest_sha256": args.manifest_sha,
        "arm": args.arm,
        "plan_sha256": plan.sha256,
        "occurrence_sha256": value_sha(slots),
    }
    if args.structural_only:
        args.output.mkdir(parents=True)
        atomic_write(
            args.output / "structural.json",
            {
                **provenance,
                "unique_original_rows": len(rows),
                "slots": len(slots),
                "groups": plan.total_groups,
                "model_loaded": False,
                "retokenized": False,
            },
        )
        return
    from transformers import AutoTokenizer

    vocabulary, special = canonical_tokenizer(args.model, config["model_files"])
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    if tokenizer.get_vocab() != vocabulary or not set(tokenizer.all_special_ids) <= set(
        special
    ):
        raise ValueError("Foundation tokenizer contract differs")
    examples = prepare_occurrences(rows, slots, plan, tokenizer, eligible, proofs)
    execute_training(config, plan, examples, args.model, args.output, provenance)


if __name__ == "__main__":
    main()
