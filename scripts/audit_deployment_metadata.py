"""Audit a built package using meta tensors; no pretrained weights or forward pass."""

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path


def checkpoint_alignment(model, headers):
    expected = {key: list(value.shape) for key, value in model.state_dict().items()}
    parameters = dict(model.named_parameters(remove_duplicate=False))
    aliases = getattr(model, "_tied_weights_keys", {})
    ignored_patterns = getattr(model, "_keys_to_ignore_on_load_unexpected", None) or []
    allowed_aliases = {}
    missing = []
    for name in set(expected) - set(headers):
        target = aliases.get(name) if isinstance(aliases, dict) else None
        if (
            target in headers
            and name in parameters
            and target in parameters
            and parameters[name] is parameters[target]
            and expected[name] == headers[target]["shape"]
        ):
            allowed_aliases[name] = target
        else:
            missing.append(name)
    unexpected = set(headers) - set(expected)
    ignored = {
        name
        for name in unexpected
        if any(re.search(pattern, name) for pattern in ignored_patterns)
    }
    unexpected -= ignored
    mismatched = sorted(
        key
        for key in set(expected) & set(headers)
        if expected[key] != headers[key]["shape"]
    )
    if missing or unexpected or mismatched:
        raise ValueError(
            json.dumps(
                {
                    "missing": sorted(missing)[:5],
                    "unexpected": sorted(unexpected)[:5],
                    "shape_mismatch": mismatched[:5],
                }
            )
        )
    return {
        "direct_tensor_names_shapes_match": len(set(expected) & set(headers)),
        "declared_tied_aliases": allowed_aliases,
        "declared_ignored_tensors": len(ignored),
        "ignored_header_elements": sum(
            math.prod(headers[key]["shape"]) for key in ignored
        ),
        "all_other_keys_shapes_match": True,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", type=Path, default=Path("lifemate"))
    args = p.parse_args()
    sys.path.insert(0, str(args.package / "scripts"))
    from count_model_tensors import read_headers
    from submission_entrypoint import verify_package

    package = verify_package(args.package)
    import torch
    import transformers
    from transformers import AutoConfig, AutoModelForCausalLM, AutoModelForMultimodalLM

    audits = {}
    for role, key in (("llm", "model_directory"), ("asr", "asr_directory")):
        path = args.package / package[key]
        config = AutoConfig.from_pretrained(
            path, local_files_only=True, trust_remote_code=False
        )
        factory = (
            AutoModelForMultimodalLM
            if config.model_type in {"qwen3_5", "qwen3_asr"}
            else AutoModelForCausalLM
        )
        with torch.device("meta"):
            model = factory.from_config(config, trust_remote_code=False)
            model.tie_weights()
        headers, _ = read_headers(path)
        alignment = checkpoint_alignment(model, headers)
        if any(parameter.device.type != "meta" for parameter in model.parameters()):
            raise ValueError("Metadata audit must not allocate actual model parameters")
        audits[role] = {
            **alignment,
            "unique_parameters": sum(v.numel() for v in model.parameters()),
            "conservative_header_elements": sum(
                math.prod(v["shape"]) for v in headers.values()
            ),
        }
        del model
    if (
        audits["llm"]["unique_parameters"] >= 5_000_000_000
        or sum(v["unique_parameters"] for v in audits.values()) >= 6_000_000_000
    ):
        raise ValueError("Native parameter budget exceeded")
    membership = []
    if package.get("fewshot"):
        member = json.loads(
            (args.package / package["fewshot"]["original_manifest"]).read_text()
        )
        membership = list(member["partitions"])
        if membership != ["train"]:
            raise ValueError("Portable package must not expose held-out membership")
    print(
        json.dumps(
            {
                "kind": "offline CPU/meta metadata audit only",
                "best": package["best_id"],
                "torch": torch.__version__,
                "transformers": transformers.__version__,
                "cuda_available": torch.cuda.is_available(),
                "effective_input": str(
                    Path(os.environ.get("LIFEMATE_DATA_ROOT", "data")).resolve()
                ),
                "effective_output": str(Path("result/submission.jsonl").resolve()),
                "models": audits,
                "fewshot_examples": package.get("fewshot", {}).get("examples", 0)
                if package.get("fewshot")
                else 0,
                "membership_partitions": membership,
                "weights_loaded": False,
                "forward_calls": 0,
                "cuda_verified": False,
            }
        )
    )


if __name__ == "__main__":
    main()
