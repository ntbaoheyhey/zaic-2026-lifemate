"""Measure the calibrated, global v18.1 first-token EOS decision."""

import argparse
import json
import math
import sys
from pathlib import Path

import submission_entrypoint as entry
from paired_retrieval_audio import RetrievalSample
from wiseft_audio import BatchFactory, run_panel

from lifemate.run_io import atomic_json


def validate_calibration(calibration):
    tau = calibration.get("tau")
    if (
        calibration.get("status") != "local-calibration-candidate-needs-S2-S3"
        or calibration.get("sources") != 402
        or calibration.get("false_forced_empty_limit") != 2
        or not 0 <= calibration.get("false_forced_empty", 3) <= 2
        or isinstance(tau, bool)
        or not isinstance(tau, (int, float))
        or not math.isfinite(tau)
        or not 0 <= tau <= 1
    ):
        raise ValueError("E1 requires complete, feasible 402-source calibration")
    return tau


class FirstDecision:
    """A new instance belongs to one sample, across all its generation turns."""

    def __init__(self, tau, eos, call_token):
        if not math.isfinite(tau) or not 0 <= tau <= 1 or not eos or call_token in eos:
            raise ValueError("Invalid first-decision policy")
        self.tau, self.eos, self.call_token = tau, sorted(set(eos)), call_token
        self.evidence = None

    def select(self, p_eos, p_call, eos_token):
        if not all(math.isfinite(p) and 0 <= p <= 1.00001 for p in (p_eos, p_call)):
            raise ValueError("Nonfinite first-decision probability")
        if self.evidence is not None or eos_token not in self.eos:
            raise ValueError("First decision is sample-local and can run only once")
        stop = p_eos > self.tau
        chosen = eos_token if stop else self.call_token
        self.evidence = {
            "p_eos": p_eos,
            "p_call": p_call,
            "tau": self.tau,
            "stop": stop,
            "forced_token": chosen,
            "step": 0,
        }
        return chosen

    def __call__(self, input_ids, scores):
        del input_ids
        if self.evidence is not None:
            return scores
        import torch

        if scores.shape[0] != 1:
            raise ValueError("E1 requires one sample per decoding call")
        probabilities = torch.softmax(scores[0].float(), dim=-1)
        eos_probs = probabilities[self.eos]
        chosen = self.select(
            float(eos_probs.sum()),
            float(probabilities[self.call_token]),
            self.eos[int(eos_probs.argmax())],
        )
        forced = torch.full_like(scores, -float("inf"))
        forced[0, chosen] = 0
        return forced


class EosSample(RetrievalSample):
    def __init__(self, settings):
        super().__init__(settings)
        self.configure(settings)

    def configure(self, settings):
        if settings["variant"] != "e1":
            raise ValueError("Only the single calibrated E1 variant is allowed")
        self.tau = validate_calibration(settings["weight_paths"]["calibration"])
        tokens = self.backend.tokenizer.encode("<tool_call>", add_special_tokens=False)
        if len(tokens) != 1:
            raise ValueError("E1 requires the native single-token tool-call marker")
        self.call_token = tokens[0]
        self.backend.prefix_cache.clear()
        return {"variant": "e1", "tau": self.tau}

    def __call__(self, row, publish):
        decision = FirstDecision(
            self.tau, self.backend.completion_eos_ids(), self.call_token
        )
        self.backend.logits_processors = [decision]
        try:
            result = super().__call__(
                {**row, "_retrieval_arm": "main-mmr-quota"}, publish
            )
            result["trace"]["e1_first_decision"] = decision.evidence
            return result
        finally:
            self.backend.logits_processors = []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    validate_calibration(plan["calibration"])
    output = Path(plan["output"])
    output.mkdir(parents=True, exist_ok=False)
    shared = BatchFactory({"calibration": plan["calibration"]}, factory=EosSample)
    previous = entry.HardWatchdog, sys.argv
    try:
        entry.HardWatchdog = shared
        shared.variant = "e1"
        for name, panel in plan["panels"].items():
            run_panel(Path(plan["package"]), panel, output / (name + ".jsonl"))
        atomic_json(
            output / "e1.json",
            {"calibration": plan["calibration"], "receipts": shared.receipts},
        )
    finally:
        shared.close()
        entry.HardWatchdog, sys.argv = previous


if __name__ == "__main__":
    main()
