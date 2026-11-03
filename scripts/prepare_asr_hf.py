"""Port the allowlisted original ASR checkpoint to native Transformers offline.

Only configuration and tensor names change. Tensor payload bytes, including the
duplicate tied embedding/head, are preserved and verified without loading a model.
"""

import argparse
import hashlib
import json
import math
import shutil
import struct
from pathlib import Path

from count_model_tensors import read_headers


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def native_config(original):
    if original.get("model_type") != "qwen3_asr" or "thinker_config" not in original:
        raise ValueError("Expected the original allowlisted Qwen3-ASR configuration")
    thinker = original["thinker_config"]
    audio = dict(thinker["audio_config"])
    audio["model_type"] = "qwen3_asr_encoder"
    audio["max_position_embeddings"] = audio.pop("max_source_positions")
    text = dict(thinker["text_config"])
    if not text.get("tie_word_embeddings"):
        raise ValueError("Expected the audited tied ASR text embeddings")
    rope = text.get("rope_scaling")
    if rope is not None:
        if rope.get("rope_type", rope.get("type")) != "default":
            raise ValueError(
                "Only the audited default ASR rotary configuration is supported"
            )
        # The upstream ASR get_rope_index repeats the same positions on all
        # three axes. Its interleaving therefore equals ordinary 1D RoPE.
        text["rope_scaling"] = {
            k: v
            for k, v in rope.items()
            if k not in {"interleaved", "mrope_interleaved", "mrope_section", "type"}
        }
    result = {
        "architectures": ["Qwen3ASRForConditionalGeneration"],
        "model_type": "qwen3_asr",
        "audio_config": audio,
        "text_config": text,
        "audio_token_id": thinker["audio_token_id"],
        "tie_word_embeddings": True,
        "dtype": thinker.get("dtype", "bfloat16"),
    }
    if "transformers_version" in original:
        # Without this metadata, native Transformers' local tokenizer heuristic
        # incorrectly identifies this non-Mistral checkpoint as Mistral.
        result["transformers_version"] = original["transformers_version"]
    return result


def native_name(name):
    for old, new in (
        ("thinker.audio_tower.proj1.", "model.multi_modal_projector.linear_1."),
        ("thinker.audio_tower.proj2.", "model.multi_modal_projector.linear_2."),
        ("thinker.audio_tower.", "model.audio_tower."),
        ("thinker.model.", "model.language_model."),
        ("thinker.lm_head.", "lm_head."),
    ):
        if name.startswith(old):
            return new + name.removeprefix(old)
    raise ValueError("Unrecognized original ASR tensor name")


def span_digest(path, start, size):
    result = hashlib.sha256()
    with Path(path).open("rb") as handle:
        handle.seek(start)
        while size:
            block = handle.read(min(size, 1024 * 1024))
            if not block:
                raise ValueError("Truncated tensor payload")
            result.update(block)
            size -= len(block)
    return result.hexdigest()


def port_weights(source, target):
    with source.open("rb") as handle:
        length = struct.unpack("<Q", handle.read(8))[0]
        header = json.loads(handle.read(length))
        names = {k: native_name(k) for k in header if k != "__metadata__"}
        if len(set(names.values())) != len(names):
            raise ValueError("Tensor renaming collision")
        spans = sorted(v["data_offsets"] for k, v in header.items() if k in names)
        cursor = 0
        for start, end in spans:
            if start != cursor:
                raise ValueError("Tensor payload has overlapping or unclaimed bytes")
            cursor = end
        if cursor != source.stat().st_size - 8 - length:
            raise ValueError("Unexpected trailing tensor payload")
        pair = [
            header[k]
            for k in ("thinker.model.embed_tokens.weight", "thinker.lm_head.weight")
        ]
        if pair[0]["shape"] != pair[1]["shape"] or pair[0]["dtype"] != pair[1]["dtype"]:
            raise ValueError("Tied embeddings differ in shape or dtype")
        hashes = [
            span_digest(
                source,
                8 + length + v["data_offsets"][0],
                v["data_offsets"][1] - v["data_offsets"][0],
            )
            for v in pair
        ]
        if hashes[0] != hashes[1]:
            raise ValueError("Tied embedding/head values differ; refusing conversion")
        renamed = {names.get(k, k): v for k, v in header.items()}
        raw = json.dumps(renamed, separators=(",", ":")).encode()
        raw += b" " * (-len(raw) % 8)
        with target.open("xb") as output:
            output.write(struct.pack("<Q", len(raw)))
            output.write(raw)
            shutil.copyfileobj(handle, output, 1024 * 1024)
    before = span_digest(source, 8 + length, cursor)
    after = span_digest(target, 8 + len(raw), cursor)
    if before != after:
        raise ValueError("Tensor payload changed during conversion")
    return {
        "payload_sha256": before,
        "tensor_count": len(names),
        "tied_values_equal": True,
    }


def convert(source, output, entry):
    source, output = Path(source), Path(output)
    if output.exists():
        raise ValueError("Use a fresh output directory; preserve earlier artifacts")
    pin = json.loads((source / "download-manifest.json").read_text())
    if (
        pin.get("repo_id") != entry["base_model"]
        or pin.get("revision") != entry["base_revision"]
    ):
        raise ValueError("ASR source differs from the pinned allowlist")
    headers, files = read_headers(source)
    if len(files) != 1 or files[0]["file"] != "model.safetensors":
        raise ValueError("Expected the audited single-file original ASR checkpoint")
    count = sum(math.prod(v["shape"]) for v in headers.values())
    if count != entry["base_parameter_count"]:
        raise ValueError("Original ASR tensor count differs from allowlist")
    config = native_config(json.loads((source / "config.json").read_text()))
    output.mkdir(parents=True)
    for path in sorted(source.iterdir()):
        if (
            path.is_file()
            and path.suffix in {".json", ".txt", ".jinja", ".md"}
            and path.name not in {"download-manifest.json", "config.json"}
        ):
            shutil.copy2(path, output / path.name)
    proof = port_weights(source / "model.safetensors", output / "model.safetensors")
    (output / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    processor_path = output / "preprocessor_config.json"
    processor = json.loads(processor_path.read_text())
    processor["feature_extractor_type"] = "Qwen3ASRFeatureExtractor"
    processor["n_window"] = config["audio_config"]["n_window"]
    processor_path.write_text(json.dumps(processor, indent=2) + "\n")
    manifest = {
        **pin,
        "conversion": "original-ASR-to-native-Transformers-v1",
        "converter_sha256": digest(__file__),
        "source_sha256": {
            p.name: digest(p) for p in sorted(source.iterdir()) if p.is_file()
        },
        "files_sha256": {
            p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file()
        },
        "tensor_elements_conservative": count,
        "byte_preservation": proof,
        "cuda_verified": False,
        "note": "Names/config only; no retraining, dtype change or tensor deletion. Audio CUDA parity remains required.",
    }
    (output / "download-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--registry", type=Path, default=Path("configs/models.json"))
    args = parser.parse_args()
    entry = json.loads(args.registry.read_text())["qwen3-asr"]
    result = convert(args.source, args.output, entry)
    print(
        json.dumps(
            {
                "output": str(args.output),
                "tensor_elements": result["tensor_elements_conservative"],
                "bytes_preserved": True,
                "cuda_verified": False,
            }
        )
    )


if __name__ == "__main__":
    main()
