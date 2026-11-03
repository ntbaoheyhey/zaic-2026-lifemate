"""Re-render the existing G3-ready targets with the retained train-only E5 bank.

No ASR, model inference or ToolEnv replay. Prior eligible IDs and target bytes
are preserved; new overlength examples are dropped whole at the fixed cap.
"""

import argparse
import copy
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from build_trajectories import allowed_specs, distribution, render_pair
from completion_dataset import RawCompletionDataset

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.fewshot import FewShotBackend, FewShotBank
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify_paths(mapping):
    for path, expected in mapping.items():
        if digest(path) != expected:
            raise ValueError("Existing training artifact provenance changed")


def asr_training_exposures(rows, partition, copies):
    """Increase only audited ASR training exposure; heldout stays byte-identical."""
    if type(copies) is not int or not 1 <= copies <= 8:
        raise ValueError("ASR training copies must be an integer from 1 to 8")
    if partition not in {"train", "train-heldout"}:
        raise ValueError("ASR weighting is restricted to original-train subsets")
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)) or any(
        row["input_mode"] not in {"gold", "asr"} for row in rows
    ):
        raise ValueError("Expected unique audited gold/ASR training rows")
    if partition == "train-heldout" or copies == 1:
        return list(rows)
    result = list(rows)
    seen = set(ids)
    for index in range(2, copies + 1):
        for row in rows:
            if row["input_mode"] != "asr":
                continue
            ident = f"{row['id']}:asr-copy-{index}"
            if ident in seen:
                raise ValueError("ASR exposure ID collides with an existing row")
            seen.add(ident)
            result.append({**row, "id": ident})
    return result


class CaptureBackend:
    context_limit = 16384

    def __init__(self, tokenizer):
        self.tokenizer = tokenizer
        self.messages = None

    def complete(self, messages, **kwargs):
        self.messages = copy.deepcopy(messages)
        return ""


def render_source(
    trajectory,
    catalog,
    tokenizer,
    bank,
    input_mode,
    wanted,
    token_budget=2048,
    asr_aware_prompt=False,
):
    item = trajectory["item"]
    tools = [
        {"type": "function", "function": spec} for spec in allowed_specs(item, catalog)
    ]
    messages = build_messages(item, asr_aware_prompt=asr_aware_prompt)
    original_system = build_messages(item)[0]
    capture = CaptureBackend(tokenizer)
    wrapper = FewShotBackend(
        capture, bank, item, source_id=trajectory["id"], token_budget=token_budget
    )
    last_step = max(wanted)
    for index, step in enumerate([*trajectory["steps"], None]):
        if index > last_step:
            break
        # Selection sees only the known prefix, never the target assistant turn.
        wrapper.complete(messages, tools=tools, max_tokens=256, deadline=float("inf"))
        selected = wrapper.turns[-1]
        if trajectory["id"] in selected["source_ids"]:
            raise ValueError("The training question cannot demonstrate its own target")
        assistant = {"role": "assistant", "content": ""}
        if step is not None:
            assistant["tool_calls"] = [
                {
                    "id": f"call_{index}_0",
                    "type": "function",
                    "function": step["action"],
                }
            ]
        if index in wanted:
            old = wanted[index]
            if (
                old["source_id"] != trajectory["id"]
                or old["step"] != index
                or old["input_mode"] != input_mode
                or old["terminal"] != (step is None)
            ):
                raise ValueError(
                    "Source/mode/step metadata differs from the cached target"
                )
            base_messages = [original_system, *messages[1:]]
            base = render_pair(base_messages, assistant, tools, tokenizer)
            if any(
                base[key] != old[key]
                for key in (
                    "prompt",
                    "completion",
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                )
            ):
                raise ValueError("Cached G3 example cannot be reproduced exactly")
            pair = render_pair(capture.messages, assistant, tools, tokenizer)
            if pair["completion"] != old["completion"]:
                raise ValueError("Few-shot rendering changed the supervised target")
            yield (
                {
                    **{
                        key: old[key]
                        for key in (
                            "id",
                            "source_id",
                            "step",
                            "terminal",
                            "controller",
                            "input_mode",
                        )
                    },
                    **pair,
                },
                selected,
            )
        if step is None:
            break
        messages.append(assistant)
        messages.append(
            {
                "role": "tool",
                "name": step["action"]["name"],
                "tool_call_id": f"call_{index}_0",
                "content": json.dumps(
                    step["result"], ensure_ascii=False, separators=(",", ":")
                ),
            }
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--prior", type=Path, default=Path("outputs/p4-g3-bundle-01"))
    p.add_argument(
        "--replay", type=Path, default=Path("outputs/p4-g3-gold-01/replay.jsonl")
    )
    p.add_argument(
        "--replay-report", type=Path, default=Path("outputs/p4-g3-gold-01/report.json")
    )
    p.add_argument(
        "--asr-report", type=Path, default=Path("outputs/p4-g3-asr-01/report.json")
    )
    p.add_argument(
        "--asr-checkpoint",
        type=Path,
        default=Path("outputs/p4-train-asr-01/checkpoint.json"),
    )
    p.add_argument(
        "--prepared-manifest",
        type=Path,
        default=Path("outputs/p4-training-partition-01/manifest.json"),
    )
    p.add_argument(
        "--original-manifest", type=Path, default=Path("outputs/splits.json")
    )
    p.add_argument("--model", type=Path, default=Path("models/qwen3.5-4b-4bit"))
    p.add_argument("--bank", type=Path, default=Path("outputs/e5-fewshot-bank-v4-02"))
    p.add_argument("--asr-aware-prompt", action="store_true")
    p.add_argument("--asr-train-copies", type=int, choices=range(1, 9), default=1)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists() or not args.output.resolve().is_relative_to(
        Path("outputs").resolve()
    ):
        p.error("Choose a fresh local outputs directory")
    prior = json.loads((args.prior / "report.json").read_text())
    if (
        not prior["passed"]
        or prior["controller"] != "native"
        or prior["max_seq_length"] != 8072
    ):
        raise ValueError("Expected the accepted native G3 data and fixed8072 cap")
    verify_paths(prior["files_sha256"])
    verify_paths(prior["input_sha256"])
    original = json.loads(args.original_manifest.read_text())
    prepared = json.loads(args.prepared_manifest.read_text())
    if (
        prepared["provenance"]["original_manifest_sha256"]
        != digest(args.original_manifest)
        or digest(args.root / "train/train.jsonl") != original["dataset_sha256"]
    ):
        raise ValueError("Training partition or source dataset changed")
    allowed = {part: set(ids) for part, ids in prepared["partitions"].items()}
    if (
        set(allowed) != {"train", "train-heldout"}
        or allowed["train"] & allowed["train-heldout"]
        or not set.union(*allowed.values()) <= set(original["partitions"]["train"])
    ):
        raise ValueError("Only disjoint original-train subsets may be rendered")
    replay_report = json.loads(args.replay_report.read_text())
    if replay_report["files_sha256"].get(str(args.replay)) != digest(args.replay):
        raise ValueError("Gold replay differs from G3 evidence")
    asr_report = json.loads(args.asr_report.read_text())
    if asr_report["provenance"].get(str(args.asr_checkpoint)) != digest(
        args.asr_checkpoint
    ):
        raise ValueError("ASR checkpoint differs from accepted evidence")
    checkpoint = json.loads(args.asr_checkpoint.read_text())
    if checkpoint["status"] != "complete":
        raise ValueError("ASR checkpoint incomplete")
    transcripts = {row["audio"]: row["text"] for row in checkpoint["records"]}
    replay = {row["id"]: row for row in read_jsonl(args.replay)}
    raw = {
        row["id"]: row
        for row in read_jsonl(args.root / "train/train.jsonl")
        if row["id"] in set.union(*allowed.values())
    }
    bank = FewShotBank(args.bank, args.original_manifest)
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    catalog = tools_from_catalog(args.root, "train")
    args.output.mkdir(parents=True)
    counts, lengths, extra = Counter(), defaultdict(list), []
    output_rows = {part: [] for part in allowed}
    for part, allowed_ids in allowed.items():
        prior_rows = read_jsonl(args.prior / f"{part}-ready.jsonl")
        groups = defaultdict(dict)
        for row in prior_rows:
            if row["source_id"] not in allowed_ids or row["input_mode"] not in {
                "gold",
                "asr",
            }:
                raise ValueError(
                    "Prior eligible example is outside its original-train subset"
                )
            group = groups[(row["source_id"], row["input_mode"])]
            if row["step"] in group:
                raise ValueError("Duplicate source/mode/step")
            group[row["step"]] = row
        for (source_id, mode), wanted in groups.items():
            trajectory = copy.deepcopy(replay[source_id])
            if trajectory["item"] != make_input(raw[source_id], "train"):
                raise ValueError("Cached trajectory input changed")
            if mode == "asr":
                trajectory["item"] = make_input(raw[source_id], "train", transcripts)
            for row, selection in render_source(
                trajectory,
                catalog,
                tokenizer,
                bank,
                mode,
                wanted,
                asr_aware_prompt=args.asr_aware_prompt,
            ):
                counts[f"{part}:{mode}:source_ready"] += 1
                if row["total_tokens"] > 8072:
                    counts[f"{part}:{mode}:dropped_length"] += 1
                    continue
                output_rows[part].append(row)
                counts[f"{part}:{mode}:kept"] += 1
                counts[f"selected_examples:{selection['examples']}"] += 1
                lengths[part].append(row["total_tokens"])
                extra.append(selection["additional_tokens"])
        positions = {row["id"]: i for i, row in enumerate(prior_rows)}
        output_rows[part].sort(key=lambda row: positions[row["id"]])
        output_rows[part] = asr_training_exposures(
            output_rows[part], part, args.asr_train_copies
        )
        counts[f"{part}:exposures"] = len(output_rows[part])
        counts[f"{part}:asr:exposures"] = sum(
            row["input_mode"] == "asr" for row in output_rows[part]
        )
        dataset = RawCompletionDataset(output_rows[part], tokenizer, allowed_ids, 8072)
        for row in dataset._rows:
            dataset.process(row)
        output = args.output / f"{part}-ready.jsonl"
        output.write_text(
            "".join(
                json.dumps(row, ensure_ascii=False) + "\n" for row in output_rows[part]
            )
        )
    paths = [
        args.prior / "report.json",
        args.replay,
        args.replay_report,
        args.asr_report,
        args.asr_checkpoint,
        args.original_manifest,
        args.prepared_manifest,
        Path(__file__),
        Path("scripts/build_trajectories.py"),
        Path("scripts/completion_dataset.py"),
        Path("src/lifemate/fewshot.py"),
        Path("src/lifemate/native_agent.py"),
    ]
    report = {
        "kind": "CPU E5 training renderer refresh; no ASR, model inference or replay",
        "passed": True,
        "controller": "native",
        "flags": [
            "--block-repeated-calls",
            "--fewshot-bank",
            str(args.bank),
            "--fewshot-token-budget",
            "2048",
            *(["--asr-aware-prompt"] if args.asr_aware_prompt else []),
        ],
        "max_seq_length": 8072,
        "target_policy": "only previously G3-ready IDs; reproduce base prompt/target exactly, keep target bytes, drop whole overlength examples",
        "asr_train_copies": args.asr_train_copies,
        "exposure_policy": "Duplicate audited train ASR pairs only; no new source, no relaxed slot filter, heldout unchanged. Counts/tokens kept describe unique examples; exposures describe training repetitions.",
        "counts": dict(counts),
        "tokens": {part: distribution(values) for part, values in lengths.items()},
        "max_additional_tokens": max(extra, default=0),
        "bank": bank.pin,
        "input_sha256": {
            str(path.relative_to(Path.cwd()))
            if path.is_absolute()
            else str(path): digest(path)
            for path in paths
        },
        "files_sha256": {
            str(path): digest(path) for path in args.output.glob("*-ready.jsonl")
        },
        "self_demonstrations": 0,
        "model_evaluation": False,
        "quality_claim": False,
    }
    atomic_json(args.output / "report.json", report)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "examples": {part: len(rows) for part, rows in output_rows.items()},
                "counts": dict(counts),
                "max_additional_tokens": report["max_additional_tokens"],
                "model_inference": False,
            }
        )
    )


if __name__ == "__main__":
    main()
