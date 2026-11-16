"""Paired ASR2/context measurement on frozen train-heldout audio, Kaggle only."""

import argparse
import importlib.metadata
import json
import os
import time
from pathlib import Path

from asr_cuda_eval import verified_adapter
from cuda_audio import verify_checkpoint
from prepare_asr_hf import digest

from lifemate.environment_context import pack_entity_context
from lifemate.run_io import atomic_json


def verify_input(bundle):
    config = json.loads((bundle / "config.json").read_text())
    requests = json.loads((bundle / "requests.json").read_text())
    if config["partition"] != "train-heldout" or config["samples"] != 350:
        raise ValueError("Require frozen train-heldout350")
    if len(requests) != 350 or len({r["audio"] for r in requests}) != 350:
        raise ValueError("Require350 unique audio files")
    for row in requests:
        if set(row) != {"audio", "source_id", "entities"}:
            raise ValueError("No reference transcripts or supervision in ASR inputs")
        path = (bundle / row["audio"]).resolve()
        if not path.is_relative_to((bundle / "audio").resolve()) or not path.is_file():
            raise ValueError("Audio outside prepared bundle")
        if not isinstance(row["entities"], list) or any(
            not isinstance(v, str) for v in row["entities"]
        ):
            raise ValueError("Only text entities are allowed")
    return config


def infer(args):
    config = verify_input(args.bundle)
    if args.output.exists():
        raise ValueError("Use fresh outputs, never overwrite previous predictions")
    registry = json.loads((args.bundle / "models.json").read_text())
    pin = registry["qwen3-asr"]
    base = verify_checkpoint(
        args.model,
        {
            "repo_id": pin["base_model"],
            "revision": pin["base_revision"],
            "base_parameter_count": pin["base_parameter_count"],
        },
        converted=True,
    )
    adapter = verified_adapter(
        args.bundle / "training-result",
        digest(args.model / "download-manifest.json"),
        config["training_manifest_sha256"],
    )
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    import torch
    from peft import PeftModel

    from lifemate.asr import TransformersASR

    if not torch.cuda.is_available():
        raise RuntimeError("Research model inference requires Kaggle CUDA")
    backend = TransformersASR(args.model)
    backend.model = PeftModel.from_pretrained(
        backend.model, args.bundle / "training-result/adapter", is_trainable=False
    ).eval()
    count = sum(p.numel() for p in backend.model.parameters())
    if count != adapter["base_parameters"] + adapter["adapter_parameters"]:
        raise ValueError("ASR adapter tensor count differs")
    if count + registry["qwen3.5-4b"]["base_parameter_count"] >= 6_000_000_000:
        raise ValueError("Combined model budget exceeded")
    if any(p.device.type != "cuda" for p in backend.model.parameters()):
        raise ValueError("No CPU offload")
    training_run = json.loads((args.bundle / "training-result/run.json").read_text())
    checks = []
    for name, layer in backend.model.named_modules():
        if hasattr(layer, "lora_A") and "default" in layer.lora_A:
            base_weight = layer.get_base_layer().weight
            expected = base_weight.detach().clone() + layer.get_delta_weight(
                "default"
            ).to(base_weight.dtype)
            checks.append((name.removeprefix("base_model.model."), expected))
    if {name for name, _ in checks} != set(training_run["modules"]):
        raise ValueError("Loaded LoRA layer inventory differs from training")
    backend.model = backend.model.merge_and_unload(safe_merge=True)
    parameters = dict(backend.model.named_parameters())
    if any(
        not torch.equal(parameters[name + ".weight"], value) for name, value in checks
    ):
        raise ValueError("ASR2 merge differs from base plus adapter")
    count = sum(p.numel() for p in backend.model.parameters())
    if count != adapter["base_parameters"]:
        raise ValueError("Merged ASR2 count differs")
    del checks, parameters
    # Both arms share exactly these weights, runtime and greedy decoding.
    backend.model.config.use_cache = True
    requests = json.loads((args.bundle / "requests.json").read_text())
    if args.smoke:
        requests = requests[:2]
    args.output.mkdir(parents=True)
    record = {
        "status": "running",
        "platform": "kaggle",
        "partition": "train-heldout",
        "gpu": [
            torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())
        ],
        "dtype": str(backend.model.dtype),
        "actual_asr_parameters": count,
        "packages": {
            n: importlib.metadata.version(n)
            for n in ("torch", "transformers", "peft", "tokenizers")
        },
        "input_manifest_sha256": digest(args.bundle / "research-manifest.json"),
        "base": base,
        "adapter": adapter,
        "samples": len(requests),
        "asr_context_from_env": args.asr_context_from_env,
        "context_budget": 200,
        "smoke": args.smoke,
        "completed": 0,
    }
    atomic_json(args.output / "run.json", record)
    start = time.monotonic()
    with (args.output / "predictions.jsonl").open("x") as handle:
        for row in requests:
            hints = pack_entity_context(row["entities"], backend.processor.tokenizer)
            result = {"audio": row["audio"], "source_id": row["source_id"], "arms": {}}
            arms = {"asr2": ""}
            if args.asr_context_from_env:
                arms["asr2-context"] = hints
            for name, context in arms.items():
                tick = time.monotonic()
                transcript = backend.transcribe(
                    args.bundle / row["audio"], context=context
                )
                result["arms"][name] = {
                    "text": transcript,
                    "seconds": time.monotonic() - tick,
                    "context_tokens": len(
                        backend.processor.tokenizer.encode(
                            context, add_special_tokens=False
                        )
                    ),
                }
            handle.write(json.dumps(result, ensure_ascii=False) + "\n")
            handle.flush()
            record["completed"] += 1
            atomic_json(args.output / "run.json", record)
    record.update(
        status="complete",
        elapsed_seconds=time.monotonic() - start,
        predictions_sha256=digest(args.output / "predictions.jsonl"),
    )
    atomic_json(args.output / "run.json", record)
    print(
        json.dumps(
            {
                k: record[k]
                for k in ("status", "samples", "completed", "elapsed_seconds")
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--asr-context-from-env", action="store_true")
    infer(p.parse_args())
