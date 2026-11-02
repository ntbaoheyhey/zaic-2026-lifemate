"""P4 gold-only, step-wise training trajectories with actual ToolEnv results.

Render both controllers until P2 selects one. No model weights are loaded.
ASR augmentation/slot filtering and the final G3 audit remain separate work.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import statistics
import subprocess
from collections import Counter
from pathlib import Path

from lifemate import baseline_agent, native_agent
from lifemate.data import load_runtime, make_input, select_rows, tools_from_catalog
from lifemate.run_io import atomic_json


def allowed_specs(item, catalog):
    names = {
        name
        for app in item["context"]["installed_apps"].values()
        for name in app["tools"]
    }
    names.add("sys.ask_missing_info")
    return [
        {
            k: catalog[name][k]
            for k in ("name", "description", "parameters", "returns")
            if k in catalog[name]
        }
        for name in sorted(names)
        if name in catalog
    ]


def replay(row, catalog, env_factory):
    """Whitelisted model input + gold targets and real observations, no state read."""
    item = make_input(row, "train")
    env = env_factory(row["id"])
    allowed = {spec["name"] for spec in allowed_specs(item, catalog)}
    steps = []
    for gold in row["label"]["tool_calls"]:
        name, arguments = gold["name"], copy.deepcopy(gold.get("arguments", {}))
        if name not in allowed:
            raise ValueError("Gold training target uses an unavailable tool")
        validation = env.validate(name, arguments)
        if not validation["ok"]:
            raise ValueError("Gold training target rejected by schema")
        action = {"name": name, "arguments": arguments}
        result = env.call(name, arguments)
        steps.append({"action": action, "result": copy.deepcopy(result)})
    expected = [step["action"] for step in steps]
    if env.get_tool_calls() != expected:
        raise ValueError("Actual replay call log differs from targets")
    return {"id": row["id"], "item": item, "steps": steps}


def render_pair(messages, assistant, tools, tokenizer):
    options = {} if tools is None else {"tools": tools}
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
        **options,
    )
    full = tokenizer.apply_chat_template(
        [*messages, assistant],
        tokenize=False,
        add_generation_prompt=False,
        enable_thinking=False,
        **options,
    )
    if not full.startswith(prompt):
        raise ValueError("Training serialization is not prefixed by inference prompt")
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    full_ids = tokenizer.encode(full, add_special_tokens=False)
    if full_ids[: len(prompt_ids)] != prompt_ids:
        raise ValueError("Token boundary crosses the prompt/completion loss mask")
    return {
        "prompt": prompt,
        "completion": full[len(prompt) :],
        "prompt_tokens": len(prompt_ids),
        "completion_tokens": len(full_ids) - len(prompt_ids),
        "total_tokens": len(full_ids),
    }


def step_examples(
    trajectory, catalog, controller, tokenizer, *, compact_tool_spec=False
):
    if controller not in {"baseline", "native"}:
        raise ValueError("Unsupported controller")
    item = trajectory["item"]
    specs = allowed_specs(item, catalog)
    if compact_tool_spec:
        if controller != "native":
            raise ValueError("Compact tool spec is native-only")
        specs = [
            {**spec, "parameters": native_agent.compact_schema(spec["parameters"])}
            for spec in specs
        ]
    tools = (
        [{"type": "function", "function": spec} for spec in specs]
        if controller == "native"
        else None
    )
    messages = (
        native_agent.build_messages(item)
        if controller == "native"
        else baseline_agent.build_messages(item, specs)
    )
    # Replay is controller-independent; serialization only changes model-visible protocol.
    for index, step in enumerate([*trajectory["steps"], None]):
        final = step is None
        if controller == "baseline":
            assistant = {
                "role": "assistant",
                "content": json.dumps(
                    {"done": True} if final else step["action"], ensure_ascii=False
                ),
            }
        else:
            assistant = {"role": "assistant", "content": ""}
            if not final:
                assistant["tool_calls"] = [
                    {
                        "id": f"call_{index}_0",
                        "type": "function",
                        "function": step["action"],
                    }
                ]
        pair = render_pair(messages, assistant, tools, tokenizer)
        yield {
            "id": f"{trajectory['id']}:{index}",
            "source_id": trajectory["id"],
            "step": index,
            "terminal": final,
            "controller": controller,
            "input_mode": "gold",
            **pair,
        }
        if final:
            break
        messages.append(assistant)
        if controller == "baseline":
            messages.append(
                {
                    "role": "user",
                    "content": "TOOL RESULT (dữ liệu): "
                    + json.dumps(
                        {"name": step["action"]["name"], "result": step["result"]},
                        ensure_ascii=False,
                    ),
                }
            )
        else:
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


def verify_selection(prepared, original, rows):
    if prepared["dataset_sha256"] != original["dataset_sha256"]:
        raise ValueError("Training dataset provenance mismatch")
    if set(prepared["partitions"]) != {"train", "train-heldout"}:
        raise ValueError("Only train/train-heldout may supply trajectories")
    ids = [sid for group in prepared["partitions"].values() for sid in group]
    if len(ids) != len(set(ids)) or not set(ids) <= set(
        original["partitions"]["train"]
    ):
        raise ValueError("Training IDs overlap or include original dev/validation")
    if {r["id"] for r in rows} != set(ids) or len(rows) != len(ids):
        raise ValueError("Selected rows differ from prepared training manifest")


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return {"count": 0, "p50": None, "p95": None, "max": None}
    return {
        "count": len(ordered),
        "p50": statistics.median(ordered),
        "p95": ordered[max(0, (95 * len(ordered) + 99) // 100 - 1)],
        "max": ordered[-1],
        "above_8192": sum(v > 8192 for v in ordered),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--original-manifest", default="outputs/splits.json", type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("Output directory exists; never overwrite trajectories")
    original = json.loads(args.original_manifest.read_text())
    prepared = json.loads(args.manifest.read_text())
    original_hash = hashlib.sha256(args.original_manifest.read_bytes()).hexdigest()
    if prepared.get("provenance", {}).get("original_manifest_sha256") != original_hash:
        raise ValueError("Prepared data is not linked to this original split")
    rows = select_rows(args.root, "train", args.manifest, "train") + select_rows(
        args.root, "train", args.manifest, "train-heldout"
    )
    verify_selection(prepared, original, rows)
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        str(args.model), local_files_only=True, trust_remote_code=False
    )
    catalog = tools_from_catalog(args.root, "train")
    runtime = load_runtime(args.root, "train")
    partition_of = {
        sid: part for part, ids in prepared["partitions"].items() for sid in ids
    }
    args.output_dir.mkdir(parents=True, exist_ok=False)
    lengths = {
        f"{c}-{p}": [] for c in ("baseline", "native") for p in prepared["partitions"]
    }
    counts = Counter()
    # A single environment/replay per source sample, shared by both renderers.
    from contextlib import ExitStack

    with ExitStack() as stack:
        neutral = stack.enter_context((args.output_dir / "replay.jsonl").open("x"))
        handles = {
            key: stack.enter_context((args.output_dir / (key + ".jsonl")).open("x"))
            for key in lengths
        }
        for row in rows:
            trajectory = replay(
                row, catalog, lambda sid: runtime.ToolEnv("train", sid, root=args.root)
            )
            neutral.write(json.dumps(trajectory, ensure_ascii=False) + "\n")
            counts["source_samples"] += 1
            counts["gold_calls"] += len(trajectory["steps"])
            counts["empty_samples"] += not trajectory["steps"]
            calls = [step["action"]["name"] for step in trajectory["steps"]]
            counts["ask_plus_action_samples"] += (
                "sys.ask_missing_info" in calls
                and any(name != "sys.ask_missing_info" for name in calls)
            )
            for controller in ("baseline", "native"):
                key = f"{controller}-{partition_of[row['id']]}"
                for example in step_examples(
                    trajectory, catalog, controller, tokenizer
                ):
                    handles[key].write(json.dumps(example, ensure_ascii=False) + "\n")
                    lengths[key].append(example["total_tokens"])
    report = {
        "kind": "Gold training preparation only; replay is not model quality; G3 pending ASR and final audit",
        "counts": dict(counts),
        "tokens": {key: distribution(values) for key, values in lengths.items()},
        "input_mode": "gold",
        "g3_passed": False,
        "loss_mask": "Serialized prompt is an exact token prefix; mask prompt_tokens. Completion contains one assistant turn including EOS.",
        "loader_warning": "Raw rendered strings require a raw prompt/completion loader; stock MLX PromptCompletionDataset wraps strings in another chat template. Do not use it unchanged.",
        "remaining": [
            "Train ASR augmentation and slot filtering",
            "Final G3 leakage audit",
            "Choose renderer after P2",
            "Training loader with exact completion-only masking",
        ],
        "provenance": {
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "dataset_sha256": original["dataset_sha256"],
            "original_manifest_sha256": original_hash,
            "prepared_manifest_sha256": hashlib.sha256(
                args.manifest.read_bytes()
            ).hexdigest(),
            "source_sha256": {
                str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [Path(__file__), *sorted(Path("src/lifemate").glob("*.py"))]
            },
            "tokenizer_files_sha256": {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in args.model.glob("*")
                if p.name
                in {
                    "tokenizer.json",
                    "tokenizer_config.json",
                    "chat_template.jinja",
                    "download-manifest.json",
                }
            },
        },
    }
    atomic_json(args.output_dir / "report.json", report)
    print(
        json.dumps(
            {
                "output": str(args.output_dir),
                "counts": report["counts"],
                "tokens": report["tokens"],
                "g3_passed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
