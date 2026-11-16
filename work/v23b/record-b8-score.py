"""Record the user's B8 score and one remaining portal submission."""
import copy
import json
from pathlib import Path

from kaggle_common import BUS, atomic_json, load, locked, now, sha
from v22_results import append_results

stamp = now().isoformat()
public = Path("outputs/public/v23-c2-c1178-alpha1-wpl-all-public.jsonl")
validation = load(public.with_suffix(".validation.json"))
done = load(BUS / "v23B-B8.done")
assert validation["kit_validation_exit"] == 0 and validation["samples"] == 634
assert sha(public) == done["sha256"] == validation["sha256"]

with locked(BUS / "B-NOW.md"):
    path = BUS / "B-NOW.md"
    lines = path.read_text().splitlines()
    lines = [
        "ASR decision: B8 public49.06;adopt same-C2 gain1.52;global BEST49.68 unchanged;one upload remains today."
        if line.startswith("ASR ") else line for line in lines
    ]
    lines[-1] = "Updated: " + stamp
    path.write_text("\n".join(lines) + "\n")

budget = {
    "time": stamp, "date_vn": "2026-11-14", "remaining": 1,
    "source": "User explicitly reports one portal submission remains today",
    "overall_best_public": 49.68,
    "overall_best_source": "User confirmation; A-NOW F5-c1646 alpha1 plus W-PM e4",
    "request_to_A": "Coordinate the final daily upload across the ready queue and the new adopted ASR. B4 continues without a reserved portal slot. User uploads; generating files does not spend portal submissions.",
}
with locked(BUS / "B2A.json"):
    data = load(BUS / "B2A.json")
    previous = copy.deepcopy(data["asr_final"])
    candidate = copy.deepcopy(data["asr_wpl_all_candidate"])
    if previous.get("public_file") != str(public):
        assert 49.06 >= round(previous["public_score"] + 0.3, 8)
        data["asr_previous_public_selected"] = previous
    assert candidate["name"] == "W-PL" and candidate["epoch"] == 4
    assert candidate["heldout"] is False
    total = candidate["parameters_conservative"] + 4411424256
    assert total < 6000000000
    selected = {
        **candidate, "status": "PUBLIC_SELECTED_INFERENCE_EXPORT",
        "public_score": 49.06, "public_file": str(public),
        "public_sha256": sha(public), "public_watchdog": 50,
        "public_empty": 55, "public_timeouts": 0,
        "public_execution_errors": 3, "public_cuda_oom": 3,
        "public_t4_asr_seconds_per_sample": done["public_t4_asr_seconds_per_sample"],
        "t4_asr_seconds_max": done["t4_asr_seconds_max"],
        "selected_at": stamp,
        "selection": "Merged v23-B same C2-c1178 alpha1 comparison;49.06>=47.54+0.30",
        "previous_asr": "W-PL epoch4 ASR_TRAIN4502",
        "previous_public_score": 47.54, "public_gain": 1.52,
        "adoption_threshold": 47.84, "next_same_llm_asr_threshold": 49.36,
        "score_source": "User reported49.06000 for this exact B8 public file",
        "conservative_total": total, "params": candidate["parameters_conservative"],
        "training_scope": "All5036 train clips; ASR_DEV534 is in-sample; no public audio used for training",
        "private_dataset": candidate["dataset_slug"], "asr_final_changed": True,
        "a30_latency_status": "ESTIMATE_ONLY_631_COMPLETE_3_T4_OOM",
        "a30_latency_evidence": str(BUS / "v23-wpl-all-component-latency.json"),
        "global_best_public_score": 49.68, "global_best_changed": False,
        "note": "Public-selected all-clips W-PL. Three T4 OOMs excluded from completed latency estimates; A30 unmeasured. ASR_DEV is in-sample; public decided adoption. Overall BEST remains49.68 from A. No packaging.",
    }
    data["asr_final"] = selected
    data["asr_for_eval"] = copy.deepcopy(selected)
    data["asr_wpl_all_candidate"].update(
        status="PUBLIC_ADOPTED", public_score=49.06,
        public_file=str(public), selected_at=stamp,
    )
    data["asr_wpl_all_public"].update(
        status="SCORED_ADOPTED", public_score=49.06,
        score_source="user_report_current_chat", score_received_at=stamp,
        adopted=True, public_gain=1.52, asr_final_changed=True,
        global_best_public_score=49.68, global_best_changed=False,
        next="Scored and adopted for ASR; overall best49.68 unchanged; one remaining portal upload coordinated with A.",
    )
    data["public_submission_budget_notice"] = budget
    data["asr_adoption_notice"] = {
        "time": stamp, "model": "W-PL all5036 epoch4",
        "public_score_same_C2": 49.06, "previous_same_C2": 47.54, "gain": 1.52,
        "overall_best_public": 49.68, "overall_best_changed": False,
        "new_source": candidate["dataset_slug"], "source_type": "private_dataset",
        "dataset_version": 1, "model_path": ".", "model_sha256": candidate["sha256"],
        "request_to_A": "Use the new public-selected ASR for future public candidates, including a best-LLM combination if justified. Preserve running job pins. ASR_DEV is now in-sample; compare LLM checkpoints using a common ASR and mark scope. One portal upload remains today.",
    }
    data["public_score_notice"] = {
        "time": stamp, "file": str(public), "public_score": 49.06,
        "status": "SCORED_ADOPTED",
        "request": "A: remove B8 from pending-score/upload-next; overall BEST49.68 unchanged; one upload remains today.",
        "shipping_asr_changed": True, "global_best_changed": False, "B4_epochs": 6,
    }
    for key, value in data.items():
        if key.startswith("v23") and isinstance(value, dict) and isinstance(value.get("B8"), dict):
            value["B8"].update(
                status="DONE_PUBLIC_ADOPTED", public_score=49.06,
                public_file=str(public), completed_at=stamp,
                next="Closed; all-clips W-PL selected for ASR; overall BEST49.68 unchanged.",
            )
    data["updated"] = stamp
    atomic_json(BUS / "B2A.json", data)
atomic_json(BUS / "asr-final-wpl-all-epoch4.json", selected)

with locked(BUS / "B2C.json"):
    data = load(BUS / "B2C.json")
    data.update(asr_final=copy.deepcopy(selected), updated=stamp, public_submission_budget_notice=budget)
    atomic_json(BUS / "B2C.json", data)
with locked(public.with_suffix(".validation.json")):
    validation.update(public_score=49.06, score_source="user_report", score_received_at=stamp)
    atomic_json(public.with_suffix(".validation.json"), validation)
row = {
    "session": "B", "time": stamp,
    "model": "C2-c1178 alpha1 + W-PL all5036 epoch4", "checkpoint": "C2-c1178",
    "recipe": "Same frozen C2-c1178 alpha1 inference; only ASR changed to all5036 W-PL epoch4",
    "epoch": 4, "metric": "public_score", "value": 49.06, "clips": 1933,
    "samples": 634, "job": "v23b-c1178-wpl-all-public-01",
    "asr": "W-PL", "watchdog": 50, "file": str(public), "sha256": sha(public),
    "source": "user_report", "previous_best_same_llm_asr": 47.54,
    "gain": 1.52, "adoption_threshold": 47.84, "adopted": True,
    "empty": 55, "timeouts": 0, "execution_errors": 3, "cuda_oom": 3,
    "overall_best_public": 49.68, "overall_best_changed": False,
}
added = append_results(BUS / "RESULTS.jsonl", [row])
with locked(BUS / "v23B-B8.done"):
    done.update(
        public_score=49.06, score_source="user_report", score_received_at=stamp,
        adopted=True, asr_final_changed=True, overall_best_public=49.68,
        overall_best_changed=False,
    )
    atomic_json(BUS / "v23B-B8.done", done)
with locked(BUS / "PUBLIC.md"):
    path = BUS / "PUBLIC.md"
    text = path.read_text()
    marker = "B8 user score49.06000"
    if marker not in text:
        text += (
            "\n| " + str(public) +
            " | B | C2-c1178 alpha1 | W-PL all5036 epoch4 | 55 | 0 | 49.06000 | " +
            marker + ";same-LLM ASR+1.52;ASR adopted;overall BEST49.68 unchanged;"
            "three T4 OOMs;earlier pending B8 rows superseded. |\n\n"
            "B user budget update (" + stamp + "): exactly one portal upload remains on14November."
            " Overall BEST49.68 is unchanged. A coordinates the remaining slot;"
            " B4 continues without a reserved portal submission.\n"
        )
        path.write_text(text)
with locked(BUS / "B-NOW.md"):
    path = BUS / "B-NOW.md"
    lines = path.read_text().splitlines()
    for index, line in enumerate(lines):
        if line.startswith("ASR "):
            lines[index] = "ASR selected: W-PL all5036 e4+C2 public49.06(+1.52);next same-C2 ASR49.36;OVERALL BEST49.68 unchanged."
        if line.startswith(("B8:", "B8 READY:")):
            lines[index] = "B8 DONE/ADOPTED: public49.06;55empty/0timeout/3T4OOM;B2A asr_final/asr_for_eval updated;dev now in-sample."
        if line.startswith("Next"):
            lines[index] = "Next09:05: poll B4/read C2B;TODAY1PORTALUPLOAD_LEFT;A coordinates best combined candidate;B4 no reserved slot."
    lines[-1] = "Updated: " + stamp
    assert len(lines) <= 14
    path.write_text("\n".join(lines) + "\n")
with locked(BUS / "v23B-runbook.md"):
    path = BUS / "v23B-runbook.md"
    text = path.read_text()
    marker = "- User update14November09:00: B8 public49.06000"
    if marker not in text:
        text += (
            "\n" + marker + ";adopted all5036 W-PL e4 in asr_final/asr_for_eval,"
            " same-C2 gain1.52;next same-C2 ASR threshold49.36. ASR_DEV is in-sample."
            " Overall BEST49.68 (user confirmed) is unchanged. Exactly ONE portal upload"
            " remains today; coordinate through B2A with A for the strongest full-system"
            " candidate. B4 continues with six epochs and can generate its file, but has"
            " no reserved portal slot. B8 is scored; never ask for this score again.\n"
        )
        path.write_text(text)
print(json.dumps({
    "score_measurements_added": added, "ASR_adopted": True,
    "same_C2_public": 49.06, "same_C2_gain": 1.52, "overall_BEST": 49.68,
    "overall_BEST_changed": False, "remaining_portal_uploads_today": 1,
    "B4_continues": True,
}))
