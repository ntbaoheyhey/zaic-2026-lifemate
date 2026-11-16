"""Retain the exact held-out ASR inference model measured by the B3 pair."""

import json
from pathlib import Path

from v22_asr_pair import digest, qwen_merge, screened_checkpoint
from v22_release_qualify import model_record


def whisper_export(checkpoint, output):
    import torch
    from transformers import WhisperForConditionalGeneration, WhisperProcessor

    model = WhisperForConditionalGeneration.from_pretrained(
        checkpoint, dtype=torch.float16, device_map="cpu", local_files_only=True
    ).eval()
    model.config.use_cache = True
    model.generation_config.forced_decoder_ids = None
    model.half().save_pretrained(output, safe_serialization=True, max_shard_size="4GB")
    WhisperProcessor.from_pretrained(checkpoint, local_files_only=True).save_pretrained(
        output
    )


def export_for_eval(checkpoint, selected, output, qwen_base=None):
    """Export before scoring so A later reads the same FP16 files as B3."""
    checkpoint, output = Path(checkpoint), Path(output)
    if output.exists():
        raise ValueError("Never overwrite a held-out inference export")
    receipt = checkpoint.parent / "best.json"
    if digest(receipt) != selected["best_receipt_sha256"]:
        raise ValueError("Held-out checkpoint receipt changed")
    best = json.loads(receipt.read_text())
    expected = screened_checkpoint(
        best,
        {
            "model": selected["name"],
            "epoch": selected["epoch"],
            "cer": selected["cer"],
            "clips": 534,
        },
    )
    if any(selected[key] != value for key, value in expected.items()):
        raise ValueError("Selected ASR identity differs from its held-out receipt")
    if selected["kind"] == "qwen":
        if qwen_base is None:
            raise ValueError("Q-X evaluation export requires its pinned ASR2 base")
        if digest(Path(qwen_base) / "model.safetensors") != best.get(
            "initial_weights_sha256"
        ):
            raise ValueError("Q-X evaluation initialization changed")
        qwen_merge(qwen_base, checkpoint, output)
    else:
        whisper_export(checkpoint, output)
    record = model_record(output, expected)
    if record["parameters_conservative"] + 4_411_424_256 >= 6_000_000_000:
        raise ValueError("Held-out ASR exceeds the conservative parameter budget")
    record.update(
        status="EXPORTED_B3_VERDICT_PENDING",
        purpose="heldout-evaluation",
        files_bytes={
            name: (output / name).stat().st_size for name in record["files_sha256"]
        },
        source_best_sha256=selected["best_receipt_sha256"],
        local_score_sha256=selected["local_score_sha256"],
        checkpoint_sha256={
            str(p.relative_to(checkpoint)): digest(p)
            for p in checkpoint.rglob("*")
            if p.is_file()
        },
    )
    (output / "export.json").write_text(json.dumps(record, indent=2) + "\n")
    return record
