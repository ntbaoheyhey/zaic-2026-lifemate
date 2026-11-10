"""Bounded TRAIN-only sampling; preserve failures and never reload a lost worker."""

import argparse
import json
import time
from pathlib import Path

from submission_runtime import CudaSubmissionSample, HardWatchdog, atomic_json
from v19_rollout_execution import TrainingRolloutSample, attempt_key
from v19_rollout_sampling import SamplingConfig, TrainingSampler


class RolloutSample(CudaSubmissionSample):
    def __init__(self, settings):
        from wiseft_audio import TensorMixer

        if settings.get("fewshot") or settings["config"]["fewshot_token_budget"]:
            raise ValueError("TRAIN rollout recipe has no demonstrations")
        if settings["split"] != "train" or settings["variant"] != "a035":
            raise ValueError("Only the frozen TRAIN a035 recipe is supported")
        super().__init__(settings)
        self.mixer = TensorMixer(self.backend.model, settings["weight_paths"])
        self.weight_receipt = self.mixer.apply("a035")
        rows = json.loads(Path(settings["rows"]).read_text())
        sampler = TrainingSampler(
            self.backend,
            SamplingConfig(**settings["sampling"]),
            allowed_sources=settings["allowed_sources"],
            heldout_sources=settings["heldout_sources"],
        )
        self.handler = TrainingRolloutSample(
            sampler,
            rows,
            self.catalog,
            lambda source: self.runtime.ToolEnv("train", source, root=self.root),
            settings["initial_state_hashes"],
            attempts=2,
            controller_options=settings["controller_options"],
        )

    def __call__(self, row, publish):
        result = self.handler(row, publish)
        result["trace"]["weights"] = self.weight_receipt
        result["trace"]["actual_llm_parameters"] = self.tensor_count
        return result


def run_once(watchdog, attempts, output):
    """One model load, no replay/reload, durable rows for unattempted work too."""
    if not isinstance(watchdog, HardWatchdog) or not 0 < watchdog.seconds <= 30:
        raise ValueError("Require the existing <=30-second process watchdog")
    attempts = list(attempts)
    if not attempts or any(set(row) != {"id", "attempt"} for row in attempts):
        raise ValueError("Only frozen attempt identities are allowed")
    keys = [attempt_key(row["id"], row["attempt"]) for row in attempts]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate attempt")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    statuses = [dict(row, status="not_attempted") for row in attempts]
    report = {
        "attempts": statuses,
        "complete": False,
        "completed": 0,
        "worker_loads": 0,
        "reload_allowed": False,
        "training_exported": False,
    }
    atomic_json(output / "run.json", report)
    started = time.monotonic()
    try:
        watchdog.start()
        report["worker_loads"] = 1
        for index, (row, key) in enumerate(zip(attempts, keys)):
            statuses[index]["status"] = "dispatched"
            atomic_json(output / "run.json", report)
            outcome = watchdog.run(row, output / "attempts" / key)
            statuses[index].update(
                status="completed",
                stop_reason=outcome["trace"]["stop_reason"],
                outcome=f"attempts/{key}/outcome.json",
            )
            report["completed"] += 1
            report["elapsed_seconds"] = time.monotonic() - started
            atomic_json(output / "run.json", report)
            if watchdog.process is None:
                report["stopped_reason"] = "worker_lost_no_reload"
                break
        report["complete"] = report["completed"] == len(attempts)
    except BaseException as error:
        report["stopped_reason"] = type(error).__name__
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report["load_seconds"] = list(watchdog.load_seconds)
        atomic_json(output / "run.json", report)
        watchdog.close(final=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    sources = plan["settings"]["allowed_sources"]
    if len(sources) != len(set(sources)) or len(sources) != 20:
        raise ValueError("The frozen pilot has exactly twenty TRAIN parents")
    expected = [
        {"id": source, "attempt": attempt} for attempt in range(2) for source in sources
    ]
    if plan["attempts"] != expected:
        raise ValueError("Frozen two-pass attempt order changed")
    worker = HardWatchdog(RolloutSample, plan["settings"], startup=300)
    report = run_once(worker, expected, plan["output"])
    print(json.dumps({k: v for k, v in report.items() if k != "attempts"}), flush=True)
    if not report["complete"]:
        raise RuntimeError("Incomplete bounded pilot; no reload or retry")


if __name__ == "__main__":
    main()
