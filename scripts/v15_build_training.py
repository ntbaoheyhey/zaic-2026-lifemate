"""Render every eligible assistant step; no hidden states or heldout targets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from build_trajectories import step_examples
from count_model_tensors import read_headers
from p11_mmr_quota import MMRQuotaBank
from prepare_lora_plan import plan_modules
from render_fewshot_training import render_source
from v15_coverage import digest, eligible_ids, reachable_pairs, trim_post_eos
from v15_train_core import validate_rows

from lifemate.data import make_input, read_jsonl, tools_from_catalog
from lifemate.native_agent import parse_native_plan
from lifemate.run_io import atomic_json


def build(root, model, output):
    if output.exists():
        raise ValueError("Use a new bundle directory")
    from transformers import AutoTokenizer

    original_path = Path("outputs/splits.json")
    heldout_path = Path("outputs/v8-r-agent-heldout-150-01/manifest.json")
    replay_path = Path("outputs/p4-g3-gold-01/replay.jsonl")
    original = json.loads(original_path.read_text())
    heldout = json.loads(heldout_path.read_text())["ids"]
    report = json.loads(Path("outputs/p4-g3-gold-01/report.json").read_text())
    if digest(root / "train/train.jsonl") != original["dataset_sha256"] or report[
        "files_sha256"
    ][str(replay_path)] != digest(replay_path):
        raise ValueError("Frozen data or verified replay changed")
    allowed = eligible_ids(original, heldout)
    raw = {r["id"]: r for r in read_jsonl(root / "train/train.jsonl")}
    replay = {r["id"]: r for r in read_jsonl(replay_path)}
    bank = MMRQuotaBank("outputs/e5-fewshot-bank-v4-02")
    if set(heldout) & {r["id"] for r in bank.examples}:
        raise ValueError("Heldout demonstration leakage")
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    generation = json.loads((model / "generation_config.json").read_text())
    stops = generation["eos_token_id"]
    eos = {tokenizer.eos_token_id, *(stops if isinstance(stops, list) else [stops])}
    catalog = tools_from_catalog(root, "train")
    tensors, _ = read_headers(model)
    plan = plan_modules(
        json.loads((model / "config.json").read_text()),
        tensors,
        num_layers=32,
        rank=64,
        alpha=128,
    )
    output.mkdir(parents=True)
    pairs = {"none": [], "mmr_quota": []}
    for sid in allowed:
        trajectory = replay[sid]
        if (
            trajectory["item"] != make_input(raw[sid], "train")
            or [s["action"] for s in trajectory["steps"]]
            != raw[sid]["label"]["tool_calls"]
        ):
            raise ValueError("Replay does not match original training source")
        base = reachable_pairs(
            trajectory, step_examples(trajectory, catalog, "native", tokenizer)
        )
        rendered = {
            "none": list(base.values()),
            "mmr_quota": [
                row
                for row, _ in render_source(
                    trajectory, catalog, tokenizer, bank, "gold", base
                )
            ],
        }
        for arm, rows in rendered.items():
            for row in rows:
                row = trim_post_eos(row, tokenizer, eos)
                tokens = tokenizer.encode(row["completion"], add_special_tokens=False)
                parsed, _ = parse_native_plan(tokenizer.decode(tokens[:-1]), catalog)
                expected = (
                    []
                    if row["terminal"]
                    else [trajectory["steps"][row["step"]]["action"]]
                )
                if parsed != expected:
                    raise ValueError("Training target is not the real parser action")
                pairs[arm].append(row)
    pin = json.loads(Path("configs/models.json").read_text())["qwen3.5-4b"]
    provenance = {
        "original_sha256": digest(original_path),
        "heldout_sha256": digest(heldout_path),
        "replay_sha256": digest(replay_path),
        "renderer_sha256": digest(Path(__file__)),
        "bank_pin": bank.pin,
        "coverage": "All original train IDs except frozen H150; all reachable steps",
    }
    for arm, rows in pairs.items():
        folder = output / arm
        folder.mkdir()
        config = {
            "id": "B1" if arm == "mmr_quota" else "B2",
            "retrieval": arm,
            "model": {"repo_id": pin["base_model"], "revision": pin["base_revision"]},
            "base_quantization": "nf4",
            "bitsandbytes_version": "0.50.2",
            "cuda_placement": "two-gpu-layer-split",
            "cuda_attention": "memory-efficient",
            "expected_base_parameters": 4539265536,
            "asr_declared_parameters": 938008576,
            "num_layers": 32,
            "lora": {
                "rank": 64,
                "alpha": 128,
                "dropout": 0.05,
                "keys": plan["lora_parameters"]["keys"],
            },
            "expected_modules": plan["module_count"],
            "expected_adapter_parameters": plan["planned_adapter_parameters"],
            "max_seq_length": 16384,
            "learning_rate": 2e-4,
            "warmup_ratio": 0.03,
            "accumulation": 8,
            "epochs": 3,
            "seed": 2026,
            "max_grad_norm": 1.0,
            "initial_loss_scale": 128,
            "allowed_sources": allowed,
            "heldout_sources": heldout,
            "expected_pairs": 2850,
            "provenance": provenance,
        }
        validate_rows(rows, config)
        (folder / "pairs.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        )
        atomic_json(folder / "config.json", config)
        atomic_json(
            folder / "report.json",
            {
                "sources": len({r["source_id"] for r in rows}),
                "pairs": len(rows),
                "dropped": 0,
                "max_tokens": max(r["total_tokens"] for r in rows),
                "terminal": sum(r["terminal"] for r in rows),
                "parser_actions_verified": len(rows),
                "no_heldout_targets": True,
                "pairs_sha256": digest(folder / "pairs.jsonl"),
            },
        )
        print((folder / "report.json").read_text(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "model", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    build(args.root, args.model, args.output)
