"""Offline inference for the audited Gipformer v3 export (no training imports)."""

from __future__ import annotations

import hashlib
import json
import sys
import time
import wave
from pathlib import Path

PARAMETERS = 69_651_511
MODEL_SHA256 = "0e7c599ea34ae65095cc14c8e9dd494f216b9b529579ba62d24517dc714bd4cc"
REQUIRED_FILES = {
    "architecture.json",
    "bpe.model",
    "config.json",
    "model.pt",
    "tokens.txt",
}


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def verify_export(directory, manifest_sha256):
    """Pin the manifest externally, then verify every inference byte before load."""
    root = Path(directory).resolve()
    manifest = root / "ASR_RUNTIME.json"
    if digest(manifest) != manifest_sha256:
        raise ValueError("Gipformer runtime manifest differs from the frozen pin")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    provenance = record["provenance"]
    files = record["files_sha256"]
    if (
        record.get("model_key") != "gipformer15"
        or record.get("family") != "gipformer"
        or record.get("sample_rate") != 16000
        or record.get("fine_tuned") is not True
        or record.get("selected_epoch") != 2
        or provenance.get("base_parameters") != PARAMETERS
        or provenance.get("model_spec", {}).get("label_case") != "uppercase"
        or set(files) != REQUIRED_FILES
        or files.get("model.pt") != MODEL_SHA256
    ):
        raise ValueError(
            "Only the audited, noncollapsed Gipformer v3 export is allowed"
        )
    for name, expected in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or digest(path) != expected:
            raise ValueError("Gipformer inference artifact checksum mismatch")
    return record


def read_pcm16(path):
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
            16000,
            1,
            2,
        ):
            raise ValueError("Gipformer requires 16kHz mono PCM16 WAV")
        audio = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    if not len(audio):
        raise ValueError("Empty audio input")
    return audio.astype(np.float32) / 32768


class NativeGipformer:
    """Same fbank/greedy decoding as FT validation, without cross-sample caches."""

    def __init__(self, directory, icefall, manifest_sha256):
        self.record = verify_export(directory, manifest_sha256)
        import torch

        if torch.__version__ != "2.8.0+cu128" or not torch.cuda.is_available():
            raise RuntimeError("Use the isolated torch2.8/cu128 CUDA environment")
        if torch.cuda.device_count() != 1:
            raise RuntimeError("Expose exactly the same single CUDA device as the LLM")
        root, icefall = Path(directory), Path(icefall)
        recipe = icefall / "egs/librispeech/ASR/zipformer"
        sys.path[:0] = [str(recipe), str(recipe.parent), str(icefall)]
        import kaldifeat
        import sentencepiece
        from beam_search import greedy_search_batch
        from train import get_model, get_params, set_batch_count

        params = get_params()
        params.update(json.loads((root / "architecture.json").read_text()))
        model = get_model(params)
        state = torch.load(root / "model.pt", map_location="cpu", weights_only=True)
        model.load_state_dict(state["model"], strict=True)
        self.parameters = sum(p.numel() for p in model.parameters())
        if self.parameters != PARAMETERS:
            raise ValueError("Gipformer real tensor count changed")
        if params.use_ctc:
            model.ctc_output.requires_grad_(False)
            model.use_ctc = False
        self.model = model.to("cuda").eval()
        set_batch_count(self.model, 200000)
        self.torch, self.decode = torch, greedy_search_batch
        self.sp = sentencepiece.SentencePieceProcessor(
            model_file=str(root / "bpe.model")
        )
        options = kaldifeat.FbankOptions()
        options.device = torch.device("cpu")
        options.frame_opts.dither = 0
        options.frame_opts.snip_edges = False
        options.frame_opts.samp_freq = 16000
        options.mel_opts.num_bins = 80
        options.mel_opts.high_freq = -400
        self.fbank = kaldifeat.Fbank(options)

    def transcribe(self, path, deadline=None):
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        torch = self.torch
        audio = torch.from_numpy(read_pcm16(path))
        torch.cuda.reset_peak_memory_stats()
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
            features = self.fbank([audio])[0].unsqueeze(0).to("cuda")
            lengths = torch.tensor(
                [features.shape[1]], device="cuda", dtype=torch.int64
            )
            encoded, encoded_lengths = self.model.forward_encoder(features, lengths)
            tokens = self.decode(
                model=self.model, encoder_out=encoded, encoder_out_lens=encoded_lengths
            )
            text = self.sp.decode(tokens[0]).strip()
        torch.cuda.synchronize()
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("ASR deadline exceeded")
        return text, torch.cuda.max_memory_allocated() / 1024**3
