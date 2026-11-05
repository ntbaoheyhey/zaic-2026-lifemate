"""Check the isolated ASR integration against the exact v3 heldout decode."""

import argparse
import json
import os
import time
import wave
from pathlib import Path

from lifemate.gipformer_asr import GipformerASR
from lifemate.gipformer_runtime import digest
from lifemate.run_io import atomic_json


def select_preflight(rows):
    if len(rows) < 4:
        raise ValueError("Preflight needs at least four frozen audio rows")
    extremes = sorted(range(len(rows)), key=lambda i: (rows[i]["seconds"], i))
    indices = list(dict.fromkeys([0, len(rows) - 1, extremes[0], extremes[-1]]))
    indices += [i for i in extremes if i not in indices][: 4 - len(indices)]
    return indices


def validate_reference(rows, expected):
    if len(rows) != 350 or len(expected) != len(rows):
        raise ValueError("Require the complete frozen 350-audio parity set")
    if len({r["audio"] for r in rows}) != 350:
        raise ValueError("Duplicate parity audio")
    if [r["index"] for r in expected] != list(range(len(rows))):
        raise ValueError("Reference decode order changed")


def probe(args):
    args.output.mkdir(parents=True, exist_ok=False)
    pins = json.loads(args.pins.read_text())
    manifest = args.data / "manifest.json"
    if digest(manifest) != pins["data_manifest_sha256"]:
        raise ValueError("ASR data split changed")
    files = json.loads(manifest.read_text())["files_sha256"]
    heldout = args.data / "train-heldout.jsonl"
    if digest(heldout) != files["train-heldout.jsonl"]:
        raise ValueError("ASR heldout metadata changed")
    reference = args.model.parent / "epoch-2-heldout.jsonl"
    if digest(reference) != pins["reference_predictions_sha256"]:
        raise ValueError("Reference is not the selected Gipformer v3 decode")
    rows = [json.loads(line) for line in heldout.read_text().splitlines()]
    expected = [json.loads(line) for line in reference.read_text().splitlines()]
    validate_reference(rows, expected)
    # Only audio paths and deadlines cross the inference boundary. Targets and
    # old hypotheses are read by the comparison process, never by the decoder.
    paths = []
    for row in rows:
        path = (args.data / row["audio"]).resolve()
        if (
            not path.is_relative_to(args.data.resolve())
            or digest(path) != Path(row["audio"]).stem
        ):
            raise ValueError("Frozen audio bytes changed")
        paths.append(path)
        with wave.open(str(path), "rb") as wav:
            row["seconds"] = wav.getnframes() / wav.getframerate()
    started = time.monotonic()
    client = GipformerASR(
        args.model,
        python=args.python,
        icefall=args.icefall,
        manifest_sha256=pins["runtime_manifest_sha256"],
    )
    loading = time.monotonic() - started
    results = []
    try:
        for phase, indices in [("preflight", select_preflight(rows))] + (
            [("parity350", list(range(350)))] if args.mode == "full" else []
        ):
            predictions = []
            for index in indices:
                start = time.monotonic()
                text = client.transcribe(paths[index], deadline=start + 30)
                predictions.append(
                    {
                        "index": index,
                        "audio": rows[index]["audio"],
                        "hypothesis": text,
                        "elapsed_seconds": time.monotonic() - start,
                        "matches_frozen_v3": text == expected[index]["hypothesis"],
                    }
                )
            with (args.output / f"{phase}.jsonl").open("x") as handle:
                for row in predictions:
                    handle.write(json.dumps(row, ensure_ascii=True) + "\n")
            result = {
                "phase": phase,
                "samples": len(predictions),
                "mismatches": sum(not r["matches_frozen_v3"] for r in predictions),
                "all_nonempty": all(bool(r["hypothesis"].strip()) for r in predictions),
                "parameters": client.parameters,
                "asr_process_peak_allocated_gib": client.peak_allocated_gib,
            }
            result["passed"] = result["mismatches"] == 0 and result["all_nonempty"]
            results.append(result)
            atomic_json(args.output / "progress.json", {"phases": results})
            print(json.dumps(result), flush=True)
            if not result["passed"]:
                raise ValueError(
                    "Runtime parity failed; do not proceed to agent evaluation"
                )
    finally:
        client.close()
    summary = {
        "status": "complete",
        "mode": args.mode,
        "phases": results,
        "model_load_seconds": loading,
        "pins": pins,
        "runner_sha256": digest(__file__),
        "scope": "ASR IPC/runtime parity only; no LLM quality or end-to-end latency claim",
        "next_gate": "same-runtime ASR2 versus Gipformer agent comparison; frozen E5 and Main200",
    }
    atomic_json(args.output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "icefall", "data", "pins", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--mode", choices=("preflight", "full"), required=True)
    if not Path("/kaggle/working").is_dir():
        raise RuntimeError("Model execution is restricted to Kaggle")
    os.environ["CUDA_VISIBLE_DEVICES"] = "0"
    probe(parser.parse_args())


if __name__ == "__main__":
    main()
