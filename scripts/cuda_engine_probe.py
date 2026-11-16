"""Bounded Kaggle-only engine compatibility probe; never a quality evaluation."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import signal
import subprocess
import sys
import time
from pathlib import Path


def write_new(path, value):
    with Path(path).open("x") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write("\n")


def bounded(command, log, seconds, *, env=None):
    """Kill all engine ranks on expiry, not just their launching process."""
    with Path(log).open("x") as stream:
        process = subprocess.Popen(
            command,
            stdout=stream,
            stderr=subprocess.STDOUT,
            env=env,
            start_new_session=True,
        )
        try:
            return process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise


def verify_runtime(expected):
    import torch

    actual = {name: importlib.metadata.version(name) for name in expected}
    if actual != expected:
        raise ValueError("Engine installation changed a pinned runtime dependency")
    names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    if names != ["Tesla T4", "Tesla T4"]:
        raise ValueError("The probe requires exactly two Tesla T4 GPUs")
    if torch.version.cuda != "13.0":
        raise ValueError("CUDA runtime differs from the control")
    return {"packages": actual, "gpu_names": names, "cuda": torch.version.cuda}


def download_model(config, target):
    from huggingface_hub import snapshot_download

    if Path(target).exists():
        raise ValueError("Preserve any prior model download")
    snapshot_download(
        config["repo_id"],
        revision=config["revision"],
        local_dir=target,
        allow_patterns=[
            "*.json",
            "*.safetensors",
            "*.txt",
            "*.jinja",
            "LICENSE*",
            "README.md",
        ],
    )


def verify_model(config, target):
    from count_model_tensors import read_headers

    target = Path(target)
    for name, expected in config["files_sha256"].items():
        path = target / name
        if not path.resolve().is_relative_to(target.resolve()):
            raise ValueError("Unsafe checkpoint path")
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError("Checkpoint differs from the control")
    headers, _ = read_headers(target)
    import math

    count = sum(math.prod(value["shape"]) for value in headers.values())
    if count != config["tensor_elements"] or not 0 < count < 5_000_000_000:
        raise ValueError("LLM tensor budget differs from the control")
    return count


def worker(model, output):
    started = time.monotonic()
    from vllm import LLM, SamplingParams

    engine = LLM(
        model=str(model),
        tokenizer=str(model),
        tensor_parallel_size=2,
        dtype="float16",
        max_model_len=16384,
        max_num_seqs=1,
        max_num_batched_tokens=1024,
        gpu_memory_utilization=0.8,
        enable_prefix_caching=True,
        enable_chunked_prefill=True,
        enforce_eager=False,
        limit_mm_per_prompt={"image": 0, "video": 0},
        additional_config={"gdn_prefill_backend": "triton"},
        trust_remote_code=False,
        seed=2026,
    )
    startup = time.monotonic() - started
    result = engine.chat(
        [{"role": "user", "content": "Write the word OK."}],
        sampling_params=SamplingParams(temperature=0, max_tokens=8),
        chat_template_kwargs={"enable_thinking": False},
        use_tqdm=False,
    )
    config = engine.llm_engine.vllm_config
    graph_mode = str(config.compilation_config.cudagraph_mode)
    passed = (
        startup < 90
        and bool(result[0].outputs[0].token_ids)
        and config.cache_config.enable_prefix_caching
        and not graph_mode.endswith("NONE")
    )
    write_new(
        output,
        {
            "passed": passed,
            "startup_seconds": startup,
            "total_worker_seconds": time.monotonic() - started,
            "prefix_caching": config.cache_config.enable_prefix_caching,
            "mamba_cache_mode": config.cache_config.mamba_cache_mode,
            "cuda_graph_mode": graph_mode,
            "generated_tokens": len(result[0].outputs[0].token_ids),
            "dtype": str(config.model_config.dtype),
            "tensor_parallel_size": config.parallel_config.tensor_parallel_size,
            "quality_evaluation": False,
        },
    )


def probe(config_path, work):
    config = json.loads(Path(config_path).read_text())
    work = Path(work)
    if not Path("/kaggle/working").is_dir():
        raise RuntimeError("Model probes run only on Kaggle")
    report = {
        "id": config["id"],
        "platform": "kaggle",
        "engine": "vllm",
        "engine_version": "0.25.0",
        "passed": False,
        "quality_evaluation": False,
        "startup_limit_seconds": 90,
        "install_policy": "wheels-only-no-source-build",
    }
    stage = "install"
    try:
        if platform.python_version() != config["python_version"]:
            raise ValueError("Python version differs from the control")
        pins = [f"{key}=={value}" for key, value in config["runtime"].items()]
        exit_code = bounded(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "vllm==0.25.0",
                *pins,
            ],
            work / "install.log",
            240,
        )
        if exit_code:
            raise RuntimeError("Wheel installation failed")
        stage = "runtime"
        report["runtime"] = verify_runtime(config["runtime"])
        stage = "download"
        model = Path("/kaggle/temp/lifemate-probe-model")
        exit_code = bounded(
            [sys.executable, __file__, "--download", str(config_path), str(model)],
            work / "download.log",
            360,
        )
        if exit_code:
            raise RuntimeError("Pinned model download failed")
        report["tensor_elements"] = verify_model(config["model"], model)
        stage = "engine-startup"
        environment = dict(
            os.environ,
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            VLLM_WORKER_MULTIPROC_METHOD="spawn",
            CUDA_VISIBLE_DEVICES="0,1",
            TOKENIZERS_PARALLELISM="false",
        )
        exit_code = bounded(
            [
                sys.executable,
                __file__,
                "--worker",
                str(model),
                str(work / "worker.json"),
            ],
            work / "engine.log",
            90,
            env=environment,
        )
        if exit_code:
            raise RuntimeError("Engine worker failed")
        result = json.loads((work / "worker.json").read_text())
        report.update(result, stage="complete")
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        report.update(stage=stage, error=type(exc).__name__)
        # Diagnostics remain in private artifact logs; never include raw paths.
    write_new(work / "probe-summary.json", report)
    print(json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if (args.worker or args.download) and not Path("/kaggle/working").is_dir():
        raise RuntimeError("Model probes run only on Kaggle")
    if args.worker:
        worker(args.source, args.target)
    elif args.download:
        config = json.loads(args.source.read_text())
        download_model(config["model"], args.target)
    else:
        probe(args.source, args.target)


if __name__ == "__main__":
    main()
