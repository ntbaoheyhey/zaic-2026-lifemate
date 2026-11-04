"""Frozen split, conservative parameter accounting and paired ASR metrics."""

import hashlib
import json
import re
import unicodedata
import wave
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def whisper_parameters(config):
    """Count unique Whisper parameters from architecture; output head is tied."""
    d = config["d_model"]
    encoder_ff = config["encoder_ffn_dim"]
    decoder_ff = config["decoder_ffn_dim"]
    attention = 4 * d * d + 3 * d  # k projection has no bias
    convolutions = 3 * config["num_mel_bins"] * d + d + 3 * d * d + d
    encoder = convolutions + config["max_source_positions"] * d + 2 * d
    encoder += config["encoder_layers"] * (
        attention + 4 * d + 2 * d * encoder_ff + encoder_ff + d
    )
    decoder = (config["vocab_size"] + config["max_target_positions"]) * d + 2 * d
    decoder += config["decoder_layers"] * (
        2 * attention + 6 * d + 2 * d * decoder_ff + decoder_ff + d
    )
    return encoder + decoder


def enforce_parameter_budget(asr_parameters, config):
    total = asr_parameters + config["llm_parameters_conservative"]
    if total >= config["total_parameter_limit_exclusive"]:
        raise ValueError(f"ASR + LLM exceeds the exclusive parameter limit: {total}")
    return total


def gipformer_has_ctc(state):
    """Retain the optional pretrained CTC head instead of ignoring its weights."""
    present = [name in state for name in ("ctc_output.1.weight", "ctc_output.1.bias")]
    if any(present) and not all(present):
        raise ValueError("Incomplete pretrained Gipformer CTC head")
    return all(present)


def normalize(text):
    text = unicodedata.normalize("NFC", text).lower()
    text = "".join(" " if unicodedata.category(c).startswith("P") else c for c in text)
    return re.sub(r"\s+", " ", text).strip()


def gipformer_training_text(text):
    """The released Gipformer SentencePiece vocabulary uses uppercase letters."""
    return normalize(text).upper()


def audit_gipformer_labels(rows, tokenizer, maximum_unknown_fraction=0.01):
    total = unknown = affected = 0
    allowed_unknown = set("0123456789+")
    for row in rows:
        text = gipformer_training_text(row["text"])
        pieces = tokenizer.encode_as_immutable_proto(text).pieces
        if not text or not pieces:
            raise ValueError("Empty Gipformer training label")
        count = 0
        for piece in pieces:
            total += 1
            if piece.id == tokenizer.unk_id():
                if not piece.surface or not set(piece.surface) <= allowed_unknown:
                    raise ValueError(
                        "Gipformer label has unknown letters; check tokenizer casing"
                    )
                unknown += 1
                count += 1
        affected += count > 0
    fraction = unknown / total if total else 1.0
    if fraction > maximum_unknown_fraction:
        raise ValueError("Gipformer labels exceed the declared unknown-token limit")
    return {
        "samples": len(rows),
        "tokens": total,
        "unknown_tokens": unknown,
        "unknown_fraction": fraction,
        "rows_with_unknown": affected,
        "case": "uppercase",
        "remaining_unknown_characters_allowed": "0123456789+",
    }


def edit_distance(reference, hypothesis):
    row = list(range(len(hypothesis) + 1))
    for i, left in enumerate(reference, 1):
        next_row = [i]
        for j, right in enumerate(hypothesis, 1):
            next_row.append(
                min(next_row[-1] + 1, row[j] + 1, row[j - 1] + (left != right))
            )
        row = next_row
    return row[-1]


def score_transcripts(pairs):
    word_errors = words = char_errors = chars = 0
    for reference, hypothesis in pairs:
        ref, hyp = normalize(reference), normalize(hypothesis)
        word_errors += edit_distance(ref.split(), hyp.split())
        words += len(ref.split())
        char_errors += edit_distance(ref.replace(" ", ""), hyp.replace(" ", ""))
        chars += len(ref.replace(" ", ""))
    if not words or not chars:
        raise ValueError("Cannot score an empty reference corpus")
    return {
        "wer": word_errors / words,
        "cer": char_errors / chars,
        "word_errors": word_errors,
        "reference_words": words,
        "character_errors": char_errors,
        "reference_characters": chars,
    }


def verified_split(root, config):
    """Refuse any split changes, missing records, traversal or byte overlap."""
    root = Path(root).resolve()
    if digest(root / "manifest.json") != config["data_manifest_sha256"]:
        raise ValueError("Frozen ASR manifest hash differs from ASR2")
    manifest = json.loads((root / "manifest.json").read_text())
    if manifest["kind"] != "original-train-only-asr-v5":
        raise ValueError("Only the original-train ASR bundle is allowed")
    for name, expected in manifest["files_sha256"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or digest(path) != expected:
            raise ValueError("Changed or unsafe data file: " + name)
    sources = json.loads((root / "source-partitions.json").read_text())
    if set(sources["train"]) & set(sources["train-heldout"]):
        raise ValueError("Train/heldout sources overlap")
    records, audio_hashes = {}, {}
    for split, count in [
        ("train", config["train_audio"]),
        ("train-heldout", config["heldout_audio"]),
    ]:
        rows = [
            json.loads(line)
            for line in (root / f"{split}.jsonl").read_text().splitlines()
        ]
        if len(rows) != count or count != manifest["counts"][split]["audio"]:
            raise ValueError("Frozen split count mismatch")
        for row in rows:
            if (
                set(row) != {"audio", "text"}
                or not isinstance(row["text"], str)
                or not row["text"].strip()
            ):
                raise ValueError("Unexpected training record")
            path = (root / row["audio"]).resolve()
            if (
                not path.is_relative_to(root / "audio")
                or row["audio"] not in manifest["files_sha256"]
            ):
                raise ValueError("Audio escapes the verified bundle")
            with wave.open(str(path)) as audio:
                if (
                    audio.getframerate(),
                    audio.getnchannels(),
                    audio.getsampwidth(),
                ) != (16000, 1, 2):
                    raise ValueError("Expected 16kHz mono PCM16 audio")
                seconds = audio.getnframes() / 16000
            if not 0 < seconds <= config["max_audio_seconds"]:
                raise ValueError(
                    "Audio duration requires an explicit new policy; never truncate"
                )
            row["audio"] = str(path)
            row["seconds"] = seconds
        records[split] = rows
        audio_hashes[split] = {digest(row["audio"]) for row in rows}
    if audio_hashes["train"] & audio_hashes["train-heldout"]:
        raise ValueError("Audio bytes overlap between train and heldout")
    return records
