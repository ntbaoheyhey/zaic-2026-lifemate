"""Private, evaluation-only CUDA scoring of the authorized S1 gold prefixes."""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from submission_runtime import HardWatchdog
from v18_s1_score import assess, digest, ordered_records, summarize

from lifemate.data import read_jsonl
from lifemate.run_io import atomic_json, timestamp

ROW_KEYS = (
    "id",
    "source_id",
    "source_panel",
    "panel",
    "step",
    "terminal",
    "gold_empty",
    "prompt",
    "prompt_tokens",
    "expected_calls",
    "catalog",
)
META_KEYS = ROW_KEYS[:7]


def evaluation_rows(rows):
    """Reject incomplete or expanded panels before any private upload."""
    records = ordered_records(rows)
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Duplicate S1 decisions")
    source_sets = {}
    for panel in ("ORIG", "RN"):
        group = [r for r in records if r["panel"] == panel]
        source_sets[panel] = {(r["source_id"], r["source_panel"]) for r in group}
        if len(group) != 1027 or len(source_sets[panel]) != 302:
            raise ValueError("Require the frozen complete 302-source S1 panel")
        for name, count in (("H150", 150), ("A152", 152)):
            if sum(p == name for _, p in source_sets[panel]) != count:
                raise ValueError("Unexpected S1 source partition")
    if source_sets["ORIG"] != source_sets["RN"] or len(records) != 2054:
        raise ValueError("S1 ORIG/RN source mismatch")
    if {(r["source_id"], r["step"]) for r in records if r["panel"] == "ORIG"} != {
        (r["source_id"], r["step"]) for r in records if r["panel"] == "RN"
    }:
        raise ValueError("S1 ORIG/RN trajectory mismatch")
    return [{key: row[key] for key in ROW_KEYS} for row in records]


class CudaDecision:
    def __init__(self, settings):
        from lifemate.backends import TransformersBackend

        self.backend = TransformersBackend(
            settings["model"], precision="float16", cuda_attention="memory-efficient"
        )
        if settings.get("weights"):
            from v18_s1_cuda_weights import apply_candidate

            apply_candidate(self.backend, settings["weights"])
        self.eos = set(settings["eos_ids"])
        tokenizer = self.backend.tokenizer
        call = tokenizer.encode("<tool_call>", add_special_tokens=False)
        if len(call) != 1 or set(self.backend.completion_eos_ids()) != self.eos:
            raise ValueError("Frozen S1 tokenizer EOS/call contract changed")
        self.call_token = call[0]
        count = sum(p.numel() for p in self.backend.model.parameters())
        if not 0 < count < 5_000_000_000:
            raise ValueError("S1 model exceeds parameter budget")

    def __call__(self, row, publish):
        import torch
        from transformers import (
            LogitsProcessorList,
            StoppingCriteria,
            StoppingCriteriaList,
        )

        from lifemate.backends import FiniteLogits

        tokenizer, model = self.backend.tokenizer, self.backend.model
        ids = tokenizer.encode(row["prompt"], add_special_tokens=False)
        if len(ids) != row["prompt_tokens"] or len(ids) + 256 > 16384:
            raise ValueError("Frozen S1 prompt tokenization changed")
        tokens = torch.tensor([ids], device=model.device)
        first = {}
        started = time.monotonic()
        eos, call_token = self.eos, self.call_token

        class CaptureFirst:
            def __call__(self, input_ids, scores):
                if not first:
                    probabilities = torch.softmax(scores[0].float(), dim=-1)
                    if not torch.isfinite(probabilities).all().item():
                        raise ValueError("Nonfinite S1 first-token distribution")
                    first.update(
                        p_eos=probabilities[sorted(eos)].sum().item(),
                        p_call=probabilities[call_token].item(),
                    )
                return scores

        class EndCall(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                reply = tokenizer.decode(input_ids[0, len(ids) :].tolist())
                return "</tool_call>" in reply or time.monotonic() - started >= 29

        with torch.inference_mode():
            output = model.generate(
                tokens,
                max_new_tokens=256,
                do_sample=False,
                eos_token_id=sorted(eos),
                logits_processor=LogitsProcessorList([CaptureFirst(), FiniteLogits()]),
                stopping_criteria=StoppingCriteriaList([EndCall()]),
            )
        generated = output[0, len(ids) :].tolist()
        reply = tokenizer.decode([t for t in generated if t not in eos])
        ended = bool(generated and (generated[-1] in eos or "</tool_call>" in reply))
        timed_out = time.monotonic() - started >= 29 and not ended
        decision = {
            **{key: row[key] for key in META_KEYS},
            **first,
            "first_token": generated[0] if generated else None,
            "first_is_eos": bool(generated and generated[0] in eos),
            "generated_tokens": generated,
            "reply": reply,
            "complete": ended,
            "timed_out": timed_out,
            **assess(row, reply, complete=ended, timed_out=timed_out),
        }
        return {"prediction": {}, "trace": {}, "decision": decision}


def measure(prepared, model, output, scratch, weights=None):
    manifest = json.loads((prepared / "manifest.json").read_text())
    authorization = manifest["authorization"]
    if (
        authorization["source_count"] != 302
        or authorization["purpose"] != "S1 evaluation only"
        or authorization["public_allowed"]
        or authorization["training_allowed"]
        or authorization["final_state_files_allowed"]
        or not authorization["gold_prefixes_authorized"]
        or digest(prepared / "pairs.jsonl") != manifest["pairs_sha256"]
    ):
        raise ValueError("S1 private evaluation authorization/provenance changed")
    rows = evaluation_rows(read_jsonl(prepared / "pairs.jsonl"))
    export = json.loads((model / "run.json").read_text())
    if digest(model / "run.json") != manifest["main_export_sha256"]:
        raise ValueError("S1 must use the frozen main200 model")
    for name, expected in export["files_sha256"].items():
        if digest(model / name) != expected:
            raise ValueError("S1 model file hash changed")
    output.mkdir(parents=True, exist_ok=False)
    settings = {"model": str(model), "eos_ids": manifest["eos_ids"]}
    candidate = None
    if weights is not None:
        from v18_s1_cuda_weights import verified_plan

        candidate = verified_plan(weights, model)
        settings["weights"] = candidate
    atomic_json(
        output / "plan.json",
        {
            "created_at": timestamp(),
            "scope": "full",
            "backend": "CUDA FP16",
            "manifest_sha256": digest(prepared / "manifest.json"),
            "model_export_sha256": manifest["main_export_sha256"],
            "scorer_sha256": digest(__file__),
            "expected_rows": len(rows),
            "context_limit": 16384,
            "max_tokens": 256,
            "step_seconds": 30,
            "toolenv_calls": 0,
            "training": False,
            "evaluation_only": True,
            "candidate": candidate,
        },
    )
    results = []
    watchdog = HardWatchdog(
        CudaDecision, settings, seconds=30, startup=1200 if candidate else 600
    )
    try:
        with (output / "steps.jsonl").open("x") as handle:
            for index, row in enumerate(rows):
                attempt = scratch / f"step-{index:04}"
                outcome = watchdog.run(row, attempt)
                if outcome["trace"].get("execution_error"):
                    raise RuntimeError("S1 worker failed; preserve failed attempt")
                decision = outcome.get("decision")
                if decision is None:
                    decision = {
                        **{key: row[key] for key in META_KEYS},
                        "p_eos": None,
                        "p_call": None,
                        "first_token": None,
                        "first_is_eos": False,
                        "generated_tokens": [],
                        "reply": "",
                        "complete": False,
                        "timed_out": True,
                        **assess(row, "", complete=False, timed_out=True),
                    }
                decision["elapsed_seconds"] = outcome["trace"]["elapsed_seconds"]
                handle.write(json.dumps(decision, ensure_ascii=False) + "\n")
                handle.flush()
                results.append(decision)
                shutil.rmtree(attempt)  # Gold inputs live only in temporary storage.
                if (index + 1) % 10 == 0 or index == 0:
                    atomic_json(
                        output / "progress.json",
                        {
                            "steps": len(results),
                            "expected": len(rows),
                            "timeouts": sum(r["timed_out"] for r in results),
                            "updated_at": timestamp(),
                        },
                    )
                    print(
                        json.dumps({"steps": len(results), "expected": len(rows)}),
                        flush=True,
                    )
        summary = summarize(results)
        for panel in ("ORIG", "RN"):
            first = [r for r in results if r["panel"] == panel and r["step"] == 0]
            summary[panel]["first_decisions"] = len(first)
            summary[panel]["eos_correct"] = sum(
                r["first_token"] is not None
                and not r["timed_out"]
                and r["first_is_eos"] == r["gold_empty"]
                for r in first
            )
        atomic_json(
            output / "report.json",
            {
                "created_at": timestamp(),
                "scope": "full",
                "evaluation_only": True,
                "summary": summary,
                "steps_sha256": digest(output / "steps.jsonl"),
                "plan_sha256": digest(output / "plan.json"),
                "model_load_seconds": watchdog.load_seconds,
                "limitations": "CUDA baseline must be compared with CUDA candidates; partial MLX rows are not pooled.",
            },
        )
    finally:
        watchdog.close(final=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prepared", "model", "output", "scratch"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--weights", type=Path)
    args = parser.parse_args()
    measure(args.prepared, args.model, args.output, args.scratch, args.weights)
