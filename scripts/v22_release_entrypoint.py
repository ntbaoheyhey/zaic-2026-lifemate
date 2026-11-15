"""Offline Qwen3-2507 release: batched ASR, real ToolEnv, hard deadline, durable JSONL."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from count_model_tensors import read_headers
from submission_entrypoint import input_layout, runtime_config, runtime_root
from v20_g1_evaluate import sha, verify_files
from v21_release import contained, visible_rows
from v22_release_runtime import ReleaseStore, ReleaseWatchdog
from v24_release_qualification import execution_policy, select_panel

from lifemate.data import load_runtime

BASE = "Qwen/Qwen3-4B-Instruct-2507"


def configuration(raw):
    config = runtime_config(raw)
    if config["controller"] != "native" or config["fewshot_token_budget"] != 0:
        raise ValueError(
            "Require the selected native I10 controller without demonstrations"
        )
    # These options require hidden state or incompatible per-clip decoding.
    for flag in (
        "asr_context_from_env",
        "asr_current_beam_search",
        "asr_current_auto_language",
    ):
        if config.get(flag):
            raise ValueError("Unsupported release ASR option: " + flag)
    config.update(timeout=30, soft_deadline_seconds=27)
    return config


def release_selection(directory, release, *, require_models=True):
    """Use the same verified controller and model paths for every entrypoint."""
    if "controller_config" in release:
        from v26_release_config import FLAGS, runtime_selection

        selected = runtime_selection(directory, release, require_models=require_models)
        # Validate the inherited S1 options separately. The new flags have
        # already passed the strict config schema and require D's controller.
        keys = (*FLAGS, "max_recovery_calls")
        base = {k: v for k, v in selected["controller"].items() if k not in keys}
        selected["controller"] = {
            **configuration(base),
            **{k: selected["controller"][k] for k in keys},
        }
        return selected
    return {
        "controller": configuration(release["controller"]),
        "weights": {
            name: contained(directory, "package/models/" + name)
            for name in ("llm", "asr")
        },
    }


def verify_release(directory, *, structure_only=False, qualification_only=False):
    directory = Path(directory).resolve()
    release = json.loads((directory / "release.json").read_text())
    if (
        release.get("format") != "v22-offline"
        or release.get("base_model") != BASE
        or release.get("watchdog_seconds") != 30
        or release.get("internal_seconds") != 27
        or release.get("context_limit") != 16384
    ):
        raise ValueError("Unsupported v22 release contract")
    verify_files(directory, release["source_sha256"])
    if Path(__file__).resolve() != contained(
        directory, "package/scripts/v22_release_entrypoint.py"
    ):
        raise ValueError("Execute the verified release copy")
    selected = release_selection(directory, release, require_models=not structure_only)
    if structure_only:
        return release
    allowed = {"qualification"} if qualification_only else {"sealed"}
    if release.get("status") not in allowed:
        raise ValueError(
            "Release does not have the required sealed or qualification state"
        )
    counts = {}
    for name in ("llm", "asr"):
        model = release["models"][name]
        root = selected["weights"][name]
        verify_files(root, model["files_sha256"])
        tensors, _ = read_headers(root)
        counts[name] = sum(math.prod(t["shape"]) for t in tensors.values())
        if counts[name] != model["parameters_conservative"]:
            raise ValueError("Conservative parameter receipt changed")
        if any(t["dtype"] != "F16" for t in tensors.values()):
            raise ValueError("Release requires merged FP16 weights")
        if (
            not model.get("revision")
            or not model.get("licence")
            or not model.get("release_date")
        ):
            raise ValueError("Missing model eligibility record")
        if model["release_date"][:10] >= "2026-10-26":
            raise ValueError("Model release is after the eligibility cutoff")
    if counts["llm"] >= 5_000_000_000 or sum(counts.values()) >= 6_000_000_000:
        raise ValueError("Conservative model parameter limit exceeded")
    if release["models"]["asr"]["kind"] not in {"qwen", "whisper"}:
        raise ValueError("Unknown ASR kind")
    if release["status"] == "sealed":
        from v22_release_reproduction import verify

        verify(directory, release)
    return release


def select_rows(
    layout,
    root,
    release,
    limit,
    qualification_only,
    qualification_shard=None,
    production=False,
):
    if qualification_only and "qualification_panel" in release:
        rows = visible_rows(layout, root, release_input=True)
        rows = select_panel(rows, release, layout["split"], limit, qualification_shard)
        ids_hash = hashlib.sha256("\n".join(r["id"] for r in rows).encode()).hexdigest()
        return rows, ids_hash
    if qualification_shard is not None:
        raise ValueError("Qualification shards require a full public634 contract")
    rows = visible_rows(
        layout, root, limit=limit, release_input=True, production=production
    )
    ids_hash = hashlib.sha256("\n".join(r["id"] for r in rows).encode()).hexdigest()
    if qualification_only and (
        layout["split"] != "public_test"
        or len(rows) != 20
        or release["qualification_ids_sha256"] != ids_hash
    ):
        raise ValueError("Qualification requires its twenty fixed public IDs")
    return rows, ids_hash


class ReleaseSession:
    """The CLI and timing notebook share one model worker and output writer."""

    def __init__(self, watchdog, output, metadata, selection):
        self.watchdog = watchdog
        self.output = output
        self.metadata = metadata
        self.selection = selection
        self.rows = None

    def load(self):
        """Load models outside every sample's clock, as in the official notebook."""
        try:
            self.watchdog.start()
        except Exception as error:
            if not self.selection.get("production"):
                raise
            print(json.dumps({"model_load_error": type(error).__name__}), flush=True)
        result = {"model_load_seconds": list(self.watchdog.load_seconds)}
        print(json.dumps(result), flush=True)
        return result

    def read_samples(self):
        rows, ids_hash = select_rows(**self.selection)
        self.rows = rows
        self.metadata.update(samples=len(rows), selection_sha256=ids_hash)
        return rows

    def predict(self, *, include_time=True):
        try:
            if self.rows is None:
                self.read_samples()
            with ReleaseStore(
                self.output,
                self.metadata,
                self.rows,
                include_time=include_time,
                production=self.selection.get("production", False),
            ) as store:
                for index, row in enumerate(self.rows):
                    if index < len(store.completed):
                        continue
                    outcome = self.watchdog.run(row, store.attempts / f"{index:06d}")
                    store.append(outcome)
                    print(
                        json.dumps(
                            {
                                "id": row["id"],
                                "predict_ms": int(
                                    outcome["trace"]["elapsed_seconds"] * 1000
                                ),
                                "timed_out": bool(outcome["trace"].get("timed_out")),
                            }
                        ),
                        flush=True,
                    )
        finally:
            self.close()
        return {
            "status": "complete",
            "samples": len(self.rows),
            "cpu_smoke": self.metadata["cpu_smoke"],
            "watchdog_seconds": self.watchdog.seconds,
            "model_load_seconds": self.watchdog.load_seconds,
        }

    def close(self):
        self.watchdog.close(final=True)


def prepare_session(
    directory,
    input_directory,
    output,
    *,
    split=None,
    limit=None,
    structure_only=False,
    qualification_only=False,
    qualification_watchdog=30,
    qualification_shard=None,
    cpu_smoke=False,
    cpu_watchdog=7200,
):
    from v21_offline_guard import install

    install()
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        HF_HUB_DISABLE_TELEMETRY="1",
        PYTHONHASHSEED="2026",
    )
    if limit is not None and (type(limit) is not int or limit <= 0):
        raise ValueError("--limit must be positive")
    if cpu_smoke and (limit != 3 or qualification_only or structure_only):
        raise ValueError(
            "CPU model smoke requires exactly --limit 3 and a sealed package"
        )
    if structure_only and qualification_only:
        raise ValueError("Structural smoke does not establish CUDA parity")
    seconds, internal_seconds = execution_policy(
        qualification_only=qualification_only,
        qualification_watchdog=qualification_watchdog,
        qualification_shard=qualification_shard,
        cpu_smoke=cpu_smoke,
        cpu_watchdog=cpu_watchdog,
    )
    release = verify_release(
        directory, structure_only=structure_only, qualification_only=qualification_only
    )
    # Resolve the containing directory, never follow an existing output symlink.
    output = Path(output).absolute()
    output = output.parent.resolve() / output.name
    input_directory = Path(input_directory).resolve()
    if output.is_relative_to(input_directory):
        raise ValueError("Output must be outside the supplied input")
    production = not (qualification_only or structure_only or cpu_smoke)
    layout = input_layout(input_directory, split, production=production)
    root = runtime_root(layout, output.parent / ".runtime-input")
    selection = {
        "layout": layout,
        "root": root,
        "release": release,
        "limit": (limit or 3) if structure_only else limit,
        "qualification_only": qualification_only,
        "qualification_shard": qualification_shard,
        "production": production,
    }
    if structure_only:
        rows, _ = select_rows(**selection)
        return {
            "status": "structural-pass",
            "samples": len(rows),
            "model_loaded": False,
            "predictions_written": False,
        }
    for package, version in release["packages"].items():
        if importlib.metadata.version(package).split("+")[0] != version:
            raise ValueError("Release dependency differs from its pin: " + package)
    from v22_release_model import ReleaseSample

    selected = release_selection(directory, release)
    config = selected["controller"]
    config.update(timeout=seconds, soft_deadline_seconds=internal_seconds)
    if (
        qualification_only
        and qualification_watchdog == 50
        and "qualification_panel" not in release
    ):
        raise ValueError("P50 requires the frozen complete public634 contract")
    if cpu_smoke:
        if not math.isfinite(cpu_watchdog) or not 30 < cpu_watchdog <= 14400:
            raise ValueError("CPU diagnostic deadline must be 30..14400 seconds")
        config.update(timeout=cpu_watchdog, soft_deadline_seconds=cpu_watchdog - 30)
    settings = {
        "root": str(root),
        "split": layout["split"],
        "config": config,
        "model": str(selected["weights"]["llm"]),
        "asr_model": str(selected["weights"]["asr"]),
        "asr_kind": release["models"]["asr"]["kind"],
        "cpu_smoke": cpu_smoke,
    }
    runtime = load_runtime(root, layout["split"])
    metadata = {
        "release_sha256": sha(Path(directory) / "release.json"),
        "input_sha256": sha(layout["input"]),
        "split": layout["split"],
        "cpu_smoke": cpu_smoke,
        "cpu_watchdog": cpu_watchdog if cpu_smoke else None,
        "qualification_only": qualification_only,
        "qualification_shard": qualification_shard,
        "watchdog_seconds": seconds,
        "internal_seconds": internal_seconds,
    }
    if "config_sha256" in selected:
        metadata["controller_config_sha256"] = selected["config_sha256"]
    watchdog = ReleaseWatchdog(
        ReleaseSample,
        settings,
        lambda sample_id: runtime.ToolEnv(layout["split"], sample_id, root=root),
        seconds=seconds,
        cpu_smoke=cpu_smoke,
        qualification_only=qualification_only,
    )
    return ReleaseSession(watchdog, output, metadata, selection)


def run(directory, input_directory, output, **options):
    session = prepare_session(directory, input_directory, output, **options)
    if isinstance(session, dict):
        return session
    return session.predict()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release", type=Path, default=Path(__file__).resolve().parents[2]
    )
    parser.add_argument(
        "--input", type=Path, default=os.environ.get("LIFEMATE_DATA_ROOT", "/data")
    )
    parser.add_argument("--output", type=Path, default=Path("/result/submission.jsonl"))
    parser.add_argument("--split", choices=("train", "public_test", "private_test"))
    parser.add_argument("--limit", type=int)
    parser.add_argument("--structure-only", action="store_true")
    parser.add_argument("--qualification-only", action="store_true")
    parser.add_argument(
        "--qualification-watchdog", type=int, choices=(30, 50), default=30
    )
    parser.add_argument("--qualification-shard", type=int, choices=(0, 1))
    parser.add_argument("--cpu-smoke", action="store_true")
    parser.add_argument("--cpu-watchdog", type=float, default=7200)
    args = parser.parse_args()
    if args.input is None:
        parser.error("Set --input or LIFEMATE_DATA_ROOT")
    print(
        json.dumps(
            run(
                args.release,
                args.input,
                args.output,
                split=args.split,
                limit=args.limit,
                structure_only=args.structure_only,
                qualification_only=args.qualification_only,
                qualification_watchdog=args.qualification_watchdog,
                qualification_shard=args.qualification_shard,
                cpu_smoke=args.cpu_smoke,
                cpu_watchdog=args.cpu_watchdog,
            )
        )
    )


if __name__ == "__main__":
    main()
