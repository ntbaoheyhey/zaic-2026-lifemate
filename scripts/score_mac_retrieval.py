"""Score complete, provenance-matched Mac retrieval screens without changing BEST."""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from diagnose_runs import paired_bootstrap

from lifemate.data import load_runtime, read_jsonl, select_rows, tools_from_catalog
from lifemate.evaluate import evaluate_train
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def identify_arm(pin):
    """Never silently label a new or misspelled policy as plain BM25."""
    if pin.get("retrieval") != "bm25_request_history_v1":
        raise ValueError("Expected the frozen BM25 retrieval family")
    policies = {
        None: "main-bm25",
        "quota": "main-quota",
        "anchor": "main-anchor",
        "mmr_quota": "main-mmr-quota",
        "bm25_reverse": "main-bm25-reverse",
    }
    policy = pin.get("v11_policy")
    if policy not in policies:
        raise ValueError("Unknown retrieval policy; refuse BM25 fallback")
    if policy == "mmr_quota" and (
        pin.get("mmr_lambda") != 0.7 or pin.get("quota_max_empty") != 1
    ):
        raise ValueError("MMR differs from the frozen research12 policy")
    if policy == "bm25_reverse" and (
        pin.get("render_order") != "reverse_after_original_priority_truncation"
    ):
        raise ValueError("Reverse rendering differs from research14")
    if policy == "quota" and not pin.get("calibration_sha256"):
        raise ValueError("Quota requires the frozen train-heldout calibration")
    if policy is not None and not pin.get("policy_source_sha256"):
        raise ValueError("Missing policy source hash")
    return policies[policy]


def metadata(path):
    run = json.loads(path.with_suffix(".run.json").read_text())
    if run.get("status") != "complete" or run.get("samples") != 152:
        raise ValueError("Require complete152 metadata")
    parts = [run]
    if run.get("mode") == "aggregate_of_disjoint_chunks":
        parts = []
        for name, expected in zip(run["parts"], run["part_hashes"], strict=True):
            part_path = Path(name)
            part = json.loads(part_path.with_suffix(".run.json").read_text())
            if digest(part_path) != expected or part.get("status") != "complete":
                raise ValueError("Incomplete or changed aggregate part")
            if any(part[key] != run[key] for key in ("source_sha256", "models")):
                raise ValueError("Aggregate source/model mismatch")
            parts.append(part)
    dates = {
        datetime.fromisoformat(part["created_at"])
        .astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
        .date()
        .isoformat()
        for part in parts
    }
    if len(dates) != 1:
        raise ValueError("Require one evaluation day")
    return run, dates


def verify_pair(control, candidate, mode):
    a, ad = metadata(control)
    b, bd = metadata(candidate)
    if ad != bd or any(a[key] != b[key] for key in ("source_sha256", "models")):
        raise ValueError("Paired day, source or models differ")
    excluded = {"output", "fewshot_provenance"}
    cfg = {k: v for k, v in a["config"].items() if k not in excluded}
    other = {k: v for k, v in b["config"].items() if k not in excluded}
    if cfg != other:
        raise ValueError("Paired inference configuration differs")
    if (
        mode not in {"gold", "audio"}
        or cfg["backend"] != "mlx"
        or cfg["timeout"] != 60
        or cfg["partition"] != "dev-A"
        or bool(cfg["asr_model"]) != (mode == "audio")
        or cfg["transcripts"] is not None
    ):
        raise ValueError("Require Mac dev-A with diagnostic60 and expected input mode")
    pin = b["config"]["fewshot_provenance"]
    if any(
        pin.get(key) != value
        for key, value in a["config"]["fewshot_provenance"].items()
    ):
        raise ValueError("Candidate demonstration bank differs from control")
    return a, b, ad, identify_arm(pin)


def verify_rows(predictions, traces, ids, pin, arm):
    if (
        len(ids) != 152
        or len(set(ids)) != 152
        or len(predictions) != 152
        or len(traces) != 152
        or {p["id"] for p in predictions} != set(ids)
        or {t["id"] for t in traces} != set(ids)
    ):
        raise ValueError("Require exactly152 unique prediction and trace IDs")
    for trace in traces:
        fewshot = trace.get("fewshot")
        if fewshot is None and (trace.get("timed_out") or trace.get("execution_error")):
            continue
        if not fewshot or fewshot.get("bank") != pin:
            raise ValueError("Trace policy identity differs from run metadata")
        if fewshot.get("token_budget") != 2048:
            raise ValueError("Trace token budget differs")
        if arm == "main-bm25-reverse":
            for turn in fewshot["turns"]:
                if (
                    turn.get("rendered_source_ids") != turn["source_ids"][::-1]
                    or turn.get("rendered_prompt_tokens") != turn["prompt_tokens"]
                ):
                    raise ValueError("Reverse trace lacks matching rendered evidence")


def verify_supervisor(path, candidate):
    record = json.loads(Path(path).read_text())
    command = record.get("command", [])
    if (
        record.get("status") != "complete"
        or record.get("returncode") != 0
        or "--output" not in command
        or command.index("--output") + 1 >= len(command)
        or command[command.index("--output") + 1] != str(candidate)
    ):
        raise ValueError("Require successful terminal supervisor for this candidate")


def aggregate(score, traces):
    details = score["details"]
    return {
        **{
            k: score[k]
            for k in (
                "samples",
                "score",
                "score_with_recorded_timeouts",
                "timeouts",
                "execution_errors",
                "state_match_rate",
            )
        },
        "false_empty": sum(
            d["predicted_calls"] == 0 and d["gold_calls"] > 0 for d in details
        ),
        "true_empty_correct": sum(
            d["predicted_calls"] == d["gold_calls"] == 0
            and not d["timed_out"]
            and not d["execution_error"]
            for d in details
        ),
        "schema_rejections": sum(d["schema_rejections"] for d in details),
        "invalid_hashes": sum(not d["hash_valid"] for d in details),
        "elapsed_over30": sum(t.get("elapsed_seconds", 0) > 30 for t in traces),
    }


def qualification_gates(arm, pair, qualification, mechanism_pair=None):
    gold_pass = pair["delta_points"] >= 1
    audio_pass = (
        pair["delta_points"] > 0
        and pair["ci95"][0] > -0.5
        and qualification["false_empty_candidate"]
        <= qualification["false_empty_control"] + 2
    )
    if arm == "main-bm25-reverse":
        if mechanism_pair is None:
            raise ValueError("Reverse requires the frozen BM25 mechanism control")
        gold_pass = pair["delta_points"] > 0 and mechanism_pair["delta_points"] >= 1
        audio_pass = audio_pass and mechanism_pair["delta_points"] > 0
    elif mechanism_pair is not None:
        raise ValueError("Only reverse uses a second mechanism control")
    return gold_pass, audio_pass


def score(candidate, control, root, manifest, mode, supervisor, mechanism_control=None):
    verify_supervisor(supervisor, candidate)
    a, b, dates, arm = verify_pair(control, candidate, mode)
    if (arm == "main-bm25-reverse") != (mechanism_control is not None):
        raise ValueError("Only reverse requires a BM25 mechanism control")
    runs = [
        ("control", control, a, "main-e5"),
        ("candidate", candidate, b, arm),
    ]
    if mechanism_control is not None:
        _, mechanism_run, _, identity = verify_pair(control, mechanism_control, mode)
        verify_pair(mechanism_control, candidate, mode)
        if identity != "main-bm25":
            raise ValueError("Mechanism control must be the original BM25 policy")
        runs.append(("mechanism_control", mechanism_control, mechanism_run, identity))
    rows = select_rows(root, "train", manifest, "dev-A")
    ids = [r["id"] for r in rows]
    catalog, runtime = tools_from_catalog(root, "train"), load_runtime(root, "train")
    scores, totals = {}, {}
    for label, path, run, identity in runs:
        predictions = read_jsonl(path)
        traces = read_jsonl(path.with_suffix(".traces.jsonl"))
        verify_rows(
            predictions, traces, ids, run["config"]["fewshot_provenance"], identity
        )
        scores[label] = evaluate_train(
            rows, predictions, catalog, runtime, root, {t["id"]: t for t in traces}
        )
        totals[label] = aggregate(scores[label], traces)
    pair = paired_bootstrap(
        scores["control"], scores["candidate"], repeats=10000, seed=2026
    )
    qualification = {
        "platform": "mac-mlx",
        "partition": "dev-A",
        "input_mode": mode,
        "control_id": "main-e5",
        "samples": 152,
        "source_verified": True,
        "delta_points": pair["delta_points"],
        "ci95": pair["ci95"],
        "false_empty_candidate": totals["candidate"]["false_empty"],
        "false_empty_control": totals["control"]["false_empty"],
    }
    mechanism_pair = None
    if mechanism_control is not None:
        mechanism_pair = paired_bootstrap(
            scores["mechanism_control"], scores["candidate"], repeats=10000, seed=2026
        )
        qualification["mechanism_control"] = {
            "control_id": "main-bm25",
            "samples": 152,
            "source_verified": True,
            "delta_points": mechanism_pair["delta_points"],
            "ci95": mechanism_pair["ci95"],
            "run_sha256": digest(mechanism_control.with_suffix(".run.json")),
            "prediction_sha256": digest(mechanism_control),
        }
    gold_pass, audio_pass = qualification_gates(
        arm, pair, qualification, mechanism_pair
    )
    result = {
        "arm": arm,
        "mode": mode,
        "same_day": sorted(dates),
        "control": str(control),
        "candidate": str(candidate),
        "source_verified": True,
        "scorer_sha256": digest(__file__),
        "run_sha256": {
            "control": digest(control.with_suffix(".run.json")),
            "candidate": digest(candidate.with_suffix(".run.json")),
        },
        "prediction_sha256": {
            "control": digest(control),
            "candidate": digest(candidate),
        },
        "scores": totals,
        "paired": pair,
        "gold_to_audio_pass": gold_pass if mode == "gold" else None,
        "audio_to_kaggle_pass": audio_pass if mode == "audio" else None,
        "qualification": {arm: qualification},
        "decision": (
            ("advance-audio" if gold_pass else "reject-gold")
            if mode == "gold"
            else ("qualifies-kaggle" if audio_pass else "reject-audio")
        ),
        "limitation": "MacMLX4bit/diagnostic60s only; no BEST promotion or CUDA latency inference.",
    }
    if mechanism_control is not None:
        result["mechanism_control"] = str(mechanism_control)
        result["paired_vs_bm25"] = mechanism_pair
    return result, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidate", "control", "root", "manifest", "supervisor", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("gold", "audio"), required=True)
    parser.add_argument("--mechanism-control", type=Path)
    args = parser.parse_args()
    outputs = [
        args.output,
        args.output.with_suffix(".details.json"),
        args.output.with_suffix(".qualification.json"),
    ]
    if args.output.is_absolute() or any(p.exists() for p in outputs):
        raise ValueError("Use fresh relative score output paths")
    result, details = score(
        args.candidate,
        args.control,
        args.root,
        args.manifest,
        args.mode,
        args.supervisor,
        args.mechanism_control,
    )
    atomic_json(outputs[0], result)
    atomic_json(outputs[1], details)
    if args.mode == "audio":
        atomic_json(outputs[2], result["qualification"])
    print(json.dumps(result))


if __name__ == "__main__":
    main()
