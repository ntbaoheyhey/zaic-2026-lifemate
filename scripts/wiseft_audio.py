"""Measure fixed WiSE-FT variants with one reusable model and watchdog30."""

import argparse
import copy
import json
import multiprocessing
import sys
import time
import traceback
from contextlib import ExitStack
from pathlib import Path

import submission_entrypoint as entry
from cuda_latency import digest
from paired_retrieval_audio import RetrievalSample
from submission_runtime import HardWatchdog

from lifemate.run_io import atomic_json

VARIANTS = {
    "base": (0.0, 0.0),
    "a015": (0.15, 0.0),
    "a025": (0.25, 0.0),
    "a035": (0.35, 0.0),
    "a050": (0.5, 0.0),
    "a060": (0.6, 0.0),
    "a070": (0.7, 0.0),
    "a085": (0.85, 0.0),
    "a100": (1.0, 0.0),
    "soup": (0.5, 0.5),
    "identity": (1.0, 0.0),
}


def interpolate(base, main, second, coefficients):
    """Merge full weight deltas, never LoRA factors or inference logits."""
    a, b = coefficients
    if not 0 <= a <= 1 or not 0 <= b <= 1 or a + b > 1:
        raise ValueError("Invalid fixed interpolation coefficients")
    if base.shape != main.shape or (b and second.shape != base.shape):
        raise ValueError("Incompatible tensor shapes")
    if a == 1 and b == 0:
        return main.clone()  # Preserve every FP16 bit at the identity endpoint.
    result = base.float().mul(1 - a - b).add(main.float(), alpha=a)
    if b:
        result.add_(second.float(), alpha=b)
    return result.to(main.dtype)


def copy_soup(parameter, main, second, *, chunk_elements=4 * 1024 * 1024):
    """Copy the same FP32 soup arithmetic with bounded temporary tensors."""
    if (
        chunk_elements < 1
        or parameter.shape != main.shape
        or main.shape != second.shape
    ):
        raise ValueError("Invalid soup shape or chunk bound")
    if main.numel() <= chunk_elements:
        parameter.copy_(interpolate(main, main, second, VARIANTS["soup"]))
        return
    row_elements = main[0].numel()
    if row_elements > chunk_elements:
        for index in range(main.shape[0]):
            copy_soup(
                parameter[index],
                main[index],
                second[index],
                chunk_elements=chunk_elements,
            )
        return
    rows = chunk_elements // row_elements
    for start in range(0, main.shape[0], rows):
        part = slice(start, start + rows)
        parameter[part].copy_(
            interpolate(main[part], main[part], second[part], VARIANTS["soup"])
        )


class TensorMixer:
    def __init__(self, model, paths):
        from safetensors import safe_open

        self.model = model
        self.stack = ExitStack()
        self.maps = {}
        for role, folder in paths.items():
            mapping = {}
            for file in sorted(Path(folder).glob("*.safetensors")):
                opened = self.stack.enter_context(
                    safe_open(file, framework="pt", device="cpu")
                )
                for key in opened.keys():  # noqa: SIM118 -- safetensors is not a mapping
                    if key in mapping:
                        raise ValueError("Duplicate weight tensor")
                    mapping[key] = opened
            self.maps[role] = mapping
        self.parameters = dict(model.named_parameters())
        if set(self.parameters) != set(self.maps["main"]):
            raise ValueError("Loaded parameter names differ from main200 tensors")
        if not set(self.parameters) <= set(self.maps["base"]):
            raise ValueError("Base lacks a main200 tensor")
        if "second" in self.maps and set(self.maps["second"]) != set(self.parameters):
            raise ValueError("Soup checkpoint architecture differs")
        self.count = sum(p.numel() for p in self.parameters.values())
        if self.count >= 5_000_000_000:
            raise ValueError("LLM exceeds parameter budget")
        self.current = None

    def apply(self, variant):
        import torch

        coefficients = VARIANTS[variant]
        if coefficients[1] and "second" not in self.maps:
            raise ValueError("Soup requires its pinned second checkpoint")
        if variant != self.current:
            with torch.no_grad():
                for name, parameter in self.parameters.items():
                    main = self.maps["main"][name].get_tensor(name)
                    # Soup has zero base coefficient; avoid paging a third model.
                    base = (
                        self.maps["base"][name].get_tensor(name).to(torch.float16)
                        if sum(coefficients) < 1
                        else main
                    )
                    second = (
                        self.maps["second"][name].get_tensor(name)
                        if coefficients[1]
                        else None
                    )
                    if variant == "soup":
                        copy_soup(parameter, main, second)
                    else:
                        value = interpolate(base, main, second, coefficients)
                        parameter.copy_(value)
                    if variant == "identity" and not torch.equal(parameter.cpu(), main):
                        raise ValueError("Identity interpolation changed tensor bytes")
            torch.cuda.synchronize()
            self.current = variant
        if self.count != sum(p.numel() for p in self.model.parameters()):
            raise ValueError("Interpolation changed the parameter count")
        return {
            "variant": variant,
            "parameters": self.count,
            "coefficients": coefficients,
        }


class WiseSample(RetrievalSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.mixer = TensorMixer(self.backend.model, settings["weight_paths"])
        self.configure(settings)

    def configure(self, settings):
        from lifemate.cuda_cache import CudaPrefixCache
        from lifemate.data import load_runtime, tools_from_catalog

        self.root = Path(settings["root"])
        self.split = settings["split"]
        self.runtime = load_runtime(self.root, self.split)
        self.catalog = tools_from_catalog(self.root, self.split)
        self.initial_state_hashes = settings.get("initial_state_hashes")
        variant = settings["variant"]
        receipt = {"variant": "control", "parameters": self.mixer.count}
        if variant != "control":
            receipt = self.mixer.apply(variant)
        elif self.mixer.current is not None:
            raise ValueError("Control is permitted only before interpolation")
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        self.variant = variant
        return receipt

    def __call__(self, row, publish):
        result = super().__call__({**row, "_retrieval_arm": "main-mmr-quota"}, publish)
        result["trace"]["weight_variant"] = self.variant
        return result


def worker_loop(connection, settings, factory=WiseSample):
    try:
        started = time.monotonic()
        try:
            handler = factory(settings)
        except Exception as error:  # noqa: BLE001 -- isolated startup boundary
            frames = traceback.extract_tb(error.__traceback__)[-3:]
            connection.send(
                {
                    "ready": False,
                    "startup_error": {
                        "type": type(error).__name__,
                        "frames": [
                            {
                                "file": Path(frame.filename).name,
                                "line": frame.lineno,
                                "function": frame.name,
                            }
                            for frame in frames
                        ],
                    },
                }
            )
            return
        connection.send({"ready": True, "load_seconds": time.monotonic() - started})
        while True:
            message = connection.recv()
            if isinstance(message, dict):
                connection.send(handler.configure(message["configure"]))
                continue
            directory = Path(message)
            row = json.loads((directory / "input.json").read_text())

            def publish(value, directory=directory):
                atomic_json(directory / "progress.json", value)

            try:
                result = handler(row, publish)
            except Exception as error:  # noqa: BLE001 -- isolated model process
                result = {"error_type": type(error).__name__}
            atomic_json(directory / "result.json", result)
            connection.send("done")
    except (EOFError, BrokenPipeError):
        pass
    finally:
        connection.close()


class WiseWatchdog(HardWatchdog):
    def start(self):
        if self.process is not None:
            return
        context = multiprocessing.get_context("spawn")
        self.connection, child = context.Pipe()
        self.process = context.Process(
            target=worker_loop, args=(child, self.settings, self.factory), daemon=True
        )
        self.process.start()
        child.close()
        try:
            if not self.connection.poll(self.startup):
                raise RuntimeError("Model startup exceeded startup budget")
            ready = self.connection.recv()
            if not ready.get("ready"):
                raise RuntimeError(
                    "Worker failed to initialize: "
                    + json.dumps(ready.get("startup_error", {}), sort_keys=True)
                )
            self.load_seconds.append(ready["load_seconds"])
        except BaseException:
            super().close()
            raise

    def configure(self, settings):
        self.settings = settings
        if self.process is None:
            self.start()
        else:
            self.connection.send({"configure": settings})
            if not self.connection.poll(self.startup):
                super().close()
                raise RuntimeError("Weight preparation exceeded startup budget")
            return self.connection.recv()
        return {"variant": settings["variant"], "prepared_at_startup": True}


class BorrowedWatchdog:
    def __init__(self, worker):
        self.worker = worker
        self.offset = len(worker.load_seconds)

    @property
    def load_seconds(self):
        return self.worker.load_seconds[self.offset :]

    def run(self, row, directory):
        return self.worker.run(row, directory)

    def close(self):
        pass


class BatchFactory:
    def __init__(self, paths, factory=WiseSample):
        self.paths = paths
        self.factory = factory
        self.worker = None
        self.variant = "control"
        self.invariants = None
        self.receipts = []

    def __call__(self, handler, settings):
        settings = copy.deepcopy(settings)
        invariant = {
            k: v
            for k, v in settings.items()
            if k not in ("root", "split", "initial_state_hashes")
        }
        if self.invariants is not None and invariant != self.invariants:
            raise ValueError("Batch changed a frozen inference setting")
        self.invariants = invariant
        settings.update(
            retrieval_arms=["main-mmr-quota"],
            weight_paths=self.paths,
            variant=self.variant,
        )
        if (
            self.worker is not None
            and self.worker.settings["split"] != settings["split"]
        ):
            # The supplied ToolEnv forbids importing two split runtimes together.
            # Keep one model load for all weight variants within each panel.
            self.worker.close(final=True)
            self.worker = None
        if self.worker is None:
            self.worker = WiseWatchdog(self.factory, settings, startup=1200)
        else:
            if (
                settings["initial_state_hashes"]
                != self.worker.settings["initial_state_hashes"]
            ):
                raise ValueError("Same-split batch changed the audited environment set")
            settings["root"] = self.worker.settings["root"]
        self.receipts.append(self.worker.configure(settings))
        return BorrowedWatchdog(self.worker)

    def close(self):
        if self.worker is not None:
            self.worker.close(final=True)


def run_panel(package, panel, output, limit=None):
    sys.argv = [
        "wiseft",
        "--package",
        str(package),
        "--input",
        panel["input"],
        "--split",
        panel["split"],
        "--output",
        str(output),
        "--cuda-attention",
        "memory-efficient",
        "--cuda-dtype",
        "float16",
    ]
    if panel.get("bundle"):
        sys.argv += ["--dev-a-bundle", panel["bundle"]]
    if limit:
        sys.argv += ["--dev-a-limit", str(limit)]
    entry.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    package, output = Path(plan["package"]), Path(plan["output"])
    output.mkdir(parents=True, exist_ok=False)
    shared = BatchFactory(plan["weight_paths"])
    previous = entry.HardWatchdog, sys.argv
    try:
        entry.HardWatchdog = shared
        smoke = plan["smoke"]
        for variant in ("control", "identity"):
            shared.variant = variant
            target = output / variant / "predictions.jsonl"
            target.parent.mkdir()
            run_panel(package, smoke, target, 5)
        control = (output / "control/predictions.jsonl").read_bytes()
        identity = (output / "identity/predictions.jsonl").read_bytes()
        for variant in ("control", "identity"):
            summary = json.loads(
                (output / variant / "predictions.summary.json").read_text()
            )
            if (
                summary["samples"] != 5
                or summary["timeouts"]
                or summary["execution_errors"]
            ):
                raise ValueError("Identity smoke must finish all five samples cleanly")
        if control != identity:
            raise ValueError("Identity greedy predictions differ from current BEST")
        atomic_json(
            output / "identity-smoke.json",
            {
                "status": "PASS",
                "samples": 5,
                "control_sha256": digest(output / "control/predictions.jsonl"),
                "identity_sha256": digest(output / "identity/predictions.jsonl"),
            },
        )
        for panel_name, panel in plan["panels"].items():
            for variant in plan["variants"]:
                if variant not in VARIANTS or variant == "identity":
                    raise ValueError("Unregistered measurement variant")
                shared.variant = variant
                target = output / variant / panel_name / "predictions.jsonl"
                target.parent.mkdir(parents=True)
                run_panel(package, panel, target)
                atomic_json(
                    output / "progress.json",
                    {
                        "variant": variant,
                        "panel": panel_name,
                        "receipts": shared.receipts,
                        "batch_model_reuse": True,
                    },
                )
    finally:
        shared.close()
        entry.HardWatchdog, sys.argv = previous


if __name__ == "__main__":
    main()
