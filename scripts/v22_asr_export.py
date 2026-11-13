"""Export only a completed, promoted final ASR to merged offline FP16 tensors."""

import argparse
import json
from pathlib import Path

from v22_asr_pair import digest, qwen_merge
from v22_release_qualify import model_record


def validate_final(identity, complete, best, selection):
    """Require the fixed recipe on all train clips and its in-sample CER check."""
    profile = selection.get("augmentation_profile")
    expected_profile = (
        {key: profile[key] for key in ("id", "seed", "training_scope", "specaugment", "files_sha256")}
        if profile else None
    )
    if (identity.get("augmentation_profile") != expected_profile
            or best.get("augmentation_profile") != expected_profile):
        raise ValueError("Final ASR augmentation differs from the public-selected recipe")
    if (
        selection.get("promoted") is not True
        or not selection.get("decision_sha256")
        or identity.get("mode") != "final"
        or identity.get("fold") is not None
        or identity.get("train_clips") != 5036
        or identity.get("dev_clips") != 534
        or complete.get("smoke_passed") is not True
        or type(selection.get("epochs")) is not int
        or not 1 <= selection["epochs"] <= 16
    ):
        raise ValueError("Require a promoted complete all-train ASR fit")
    for key in ("candidate", "revision", "epochs"):
        if identity.get(key) != selection.get(key) or best.get(key) != selection.get(
            key
        ):
            raise ValueError("Final ASR differs from the selected fixed recipe")
    if (
        complete.get("epochs") != selection["epochs"]
        or best.get("epoch") != selection["epochs"]
    ):
        raise ValueError("Final ASR did not finish its selected epoch")
    if not 0 <= best.get("cer", float("inf")) < selection.get("screen_cer", -1):
        raise ValueError("Final ASR did not improve its now-seen dev CER")
    eligibility = selection["eligibility"]
    if (
        not eligibility.get("licence")
        or not eligibility.get("revision")
        or not eligibility.get("release_date")
        or eligibility["release_date"][:10] >= "2026-10-26"
    ):
        raise ValueError("Missing eligible original ASR release")
    kind = "qwen" if selection["candidate"] == "Q-X" else "whisper"
    if selection["candidate"] not in {"Q-X", "W-PL", "W-L3", "W-PM", "W-T"}:
        raise ValueError("Only a B3-promoted candidate gets a final export")
    return {**eligibility, "name": selection["candidate"], "kind": kind}


def export(final, selection_path, output, qwen_base=None):
    final, selection_path, output = map(Path, (final, selection_path, output))
    if output.exists():
        raise ValueError("Never overwrite an ASR export")
    selection = json.loads(selection_path.read_text())
    receipts = {
        name: json.loads((final / (name + ".json")).read_text())
        for name in ("identity", "complete", "best")
    }
    eligibility = validate_final(**receipts, selection=selection)
    checkpoint = final / "best"
    if eligibility["kind"] == "qwen":
        if qwen_base is None:
            raise ValueError("Q-X final export requires its exact ASR2 initialization")
        if (
            digest(Path(qwen_base) / "model.safetensors")
            != receipts["identity"]["initial_weights_sha256"]
        ):
            raise ValueError("Q-X final initialization changed")
        qwen_merge(qwen_base, checkpoint, output)
    else:
        import torch
        from transformers import WhisperForConditionalGeneration, WhisperProcessor

        model = WhisperForConditionalGeneration.from_pretrained(
            checkpoint, dtype=torch.float16, device_map="cpu", local_files_only=True
        ).eval()
        model.config.use_cache = True
        model.generation_config.forced_decoder_ids = None
        model.half().save_pretrained(
            output, safe_serialization=True, max_shard_size="4GB"
        )
        WhisperProcessor.from_pretrained(
            checkpoint, local_files_only=True
        ).save_pretrained(output)
    record = model_record(output, eligibility)
    if record["parameters_conservative"] + 4_411_424_256 >= 6_000_000_000:
        raise ValueError("Final conservative parameter total exceeds 6B")
    record.update(
        status="EXPORTED_SANITY_PENDING",
        files_bytes={
            name: (output / name).stat().st_size for name in record["files_sha256"]
        },
        epochs=selection["epochs"],
        final_dev_cer=receipts["best"]["cer"],
        heldout_dev_cer=selection["screen_cer"],
        selection_sha256=digest(selection_path),
        decision_sha256=selection["decision_sha256"],
        training_receipts_sha256={
            name: digest(final / (name + ".json")) for name in receipts
        },
        checkpoint_sha256={
            str(p.relative_to(checkpoint)): digest(p)
            for p in checkpoint.rglob("*")
            if p.is_file()
        },
        public20_sanity="PENDING",
        private_dataset="PENDING",
    )
    (output / "export.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("final", "selection", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--qwen-base", type=Path)
    args = parser.parse_args()
    result = export(args.final, args.selection, args.output, args.qwen_base)
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("status", "name", "kind", "parameters_conservative")
            }
        )
    )


if __name__ == "__main__":
    main()
