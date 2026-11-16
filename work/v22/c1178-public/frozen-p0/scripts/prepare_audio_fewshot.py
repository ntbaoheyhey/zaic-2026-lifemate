"""E5a: replace only original-train demonstration speech with accepted T009 ASR."""

import argparse
import copy
import json
import os
from collections.abc import Mapping
from pathlib import Path

from prepare_fewshot_bank import digest

from lifemate.data import make_input, select_rows
from lifemate.fewshot import FewShotBank
from lifemate.native_agent import build_messages
from lifemate.run_io import atomic_json


def replace_speech(example, row, transcripts, original_train):
    if example["id"] != row["id"] or row["id"] not in original_train:
        raise ValueError("Only the same original-train sample may supply speech")
    turns = [t for t in row.get("history", []) if t.get("role") == "user"] + [row]
    result = copy.deepcopy(example)
    users = [m for m in result["messages"] if m["role"] == "user"]
    if len(users) != len(turns) + 1:
        raise ValueError("Demonstration user-turn count differs from original row")
    gold_users = [
        m for m in build_messages(make_input(row, "train")) if m["role"] == "user"
    ]
    asr_users = [
        m
        for m in build_messages(make_input(row, "train", transcripts))
        if m["role"] == "user"
    ]
    # The renderer preserves the final-request prefix and all other user framing.
    for message, gold, recognized in zip(users[1:], gold_users, asr_users, strict=True):
        if message != gold:
            raise ValueError("Gold bank speech does not match this training source")
        message["content"] = recognized["content"]
    # Keep the original reference-token rank so changing ASR text does not
    # independently rerank candidates. Runtime still measures actual tokens.
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    p.add_argument("--bank", default="outputs/e5-fewshot-bank-v4-02", type=Path)
    p.add_argument(
        "--asr", default="outputs/p4-train-asr-01/transcripts.json", type=Path
    )
    p.add_argument(
        "--asr-report", default="outputs/p4-train-asr-01/report.json", type=Path
    )
    p.add_argument("--model", default="models/qwen3.5-4b-4bit", type=Path)
    p.add_argument("--output", default="outputs/e5a-audio-fewshot-v5-01", type=Path)
    args = p.parse_args()
    if (
        args.output.exists()
        or args.output.is_absolute()
        or not args.output.resolve().is_relative_to(Path("outputs").resolve())
    ):
        p.error("Use a new repository-relative outputs directory")
    original_path = Path("outputs/splits.json")
    original = json.loads(original_path.read_text())
    report = json.loads(args.asr_report.read_text())
    if (
        report["status"] != "complete"
        or report["provenance"]["original_manifest_sha256"] != digest(original_path)
        or report["provenance"]["dataset_sha256"] != original["dataset_sha256"]
    ):
        raise ValueError("T009 is not a completed original-train transcript run")
    bank = FewShotBank(args.bank)
    rows = {r["id"]: r for r in select_rows(args.root, "train", original_path, "train")}
    transcripts = json.loads(args.asr.read_text())
    examples = [
        replace_speech(
            e, rows[e["id"]], transcripts, set(original["partitions"]["train"])
        )
        for e in bank.examples
    ]
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    lengths = []
    for e in examples:
        tokens = tokenizer.apply_chat_template(
            e["messages"],
            tools=[],
            tokenize=True,
            add_generation_prompt=False,
            enable_thinking=False,
            return_dict=False,
        )
        if isinstance(tokens, Mapping):
            tokens = tokens["input_ids"]
        if not isinstance(tokens, list) or any(not isinstance(t, int) for t in tokens):
            raise ValueError("Tokenizer must return a flat sequence")
        lengths.append(len(tokens))
    args.output.mkdir(parents=True)
    data = args.output / "examples.jsonl"
    data.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in examples))
    manifest = json.loads((args.bank / "manifest.json").read_text())
    manifest.update(
        kind="E5a original-train ASR demonstrations; CPU preparation only",
        examples_sha256=digest(data),
        builder_sha256=digest(__file__),
        source_gold_bank_sha256=bank.pin,
        speech_source_sha256={
            str(args.asr): digest(args.asr),
            str(args.asr_report): digest(args.asr_report),
        },
        speech_variant="T009 ASR in user turns only; same examples/context/actions/results and original token-based ranking",
        asr_example_token_counts={
            "min": min(lengths),
            "max": max(lengths),
            "over_original_cap": sum(
                n > manifest["max_example_tokens"] for n in lengths
            ),
        },
        quality_claim=False,
    )
    atomic_json(args.output / "manifest.json", manifest)
    verified = FewShotBank(args.output)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "examples": len(verified.examples),
                "asr_token_counts": manifest["asr_example_token_counts"],
                "model_inference": False,
            }
        )
    )


if __name__ == "__main__":
    main()
