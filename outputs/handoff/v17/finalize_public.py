"""Finalize two complete exact-package public shards using existing validators."""

import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path[:0] = ["scripts", "src"]
from kaggle_public_shards import merge_actual_shards
from make_submission import make_submission
from validate_submission import validate
from lifemate.data import read_jsonl


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", choices=["c1-contact-ambiguity", "c2-completion-recheck", "c3-record-grounding", "c4-phone-digits", "c5-payment-source", "c6-calendar-reference", "c12-appliance-ambiguity", "c19-partial-capability"])
    parser.add_argument("--probe", action="store_true", help="Label a positive, hygienic sub-threshold A152 candidate as a probe")
    args = parser.parse_args()
    root = Path(os.environ["LIFEMATE_DATA_ROOT"])
    ids = [row["id"] for row in read_jsonl(root / "public_test/public_test.jsonl")]
    assert len(ids) == len(set(ids)) == 634
    shards, reports = [], []
    gate_parent = Path("outputs/kaggle") / f"v17-{args.candidate}-a152-01"
    for index in range(2):
        job = Path("outputs/kaggle") / f"v17-{args.candidate}-public-p{index}-01"
        result = job / "results"
        preflight = json.loads((job / "preflight.json").read_text())
        collection = json.loads((result / "collection.json").read_text())
        assert collection["job"] == job.name and collection["status"] == "COMPLETE"
        for item in collection["files"]:
            assert digest(result / item["path"]) == item["sha256"]
        assert digest(result / "package.json") == preflight["package_sha256"]
        shards.append({
            "run": json.loads((result / "predictions.run.json").read_text()),
            "selection": json.loads((job / "selection.json").read_text()),
            "predictions": read_jsonl(result / "predictions.jsonl"),
            "traces": read_jsonl(result / "predictions.traces.jsonl"),
        })
        reports.append((job, preflight, digest(result / "collection.json")))
    gate = json.loads((gate_parent / "results/a152-gate.json").read_text())
    gate_run = json.loads((gate_parent / "results/predictions.run.json").read_text())
    predictions, traces = merge_actual_shards(shards, ids, gate_run, gate, allow_v17_probe=args.probe)
    assert [row["id"] for row in predictions] == ids
    assert len(predictions) == 634
    output = Path("outputs/submissions") / f"v17-{args.candidate}-01"
    output.mkdir(exist_ok=False)
    for name, rows in [("predictions.jsonl", predictions), ("predictions.traces.jsonl", traces)]:
        (output / name).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    converted = make_submission(output / "predictions.jsonl", output / "submission.jsonl", root)
    assert converted["do_nothing_fills"] == 0
    checked = validate(output / "submission.jsonl", root, traces=output / "predictions.traces.jsonl")
    summary = {
        "id": output.name, "created_at": datetime.datetime.now().astimezone().isoformat(),
        "package_sha256": gate["package_sha256"], "entrypoint_sha256": gate["entrypoint_sha256"],
        "gate": str(gate_parent / "results/a152-gate.json"), "gate_score": gate["score"],
        "conversion": converted, "validation": checked, "public_score": None,
        "purpose": "v17 probe; positive sub-threshold A152" if args.probe else "v17 promoted candidate public confirmation; no per-sample public tuning",
        "probe": args.probe, "A152_promotion_gate_passed": gate["gate"]["passed"],
        "A152": gate["score"], "A152_delta": gate["delta"], "portal_submitted": False,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    changes = {
        "c1-contact-ambiguity": ("Clarify ambiguous contact recipients from actual search results", "Hỏi lại khi kết quả tìm danh bạ có nhiều người trùng tên"),
        "c2-completion-recheck": ("One bounded action-completeness recheck after read-only early stop", "Kiểm tra lại một lần khi dừng sớm sau bước tra cứu"),
        "c3-record-grounding": ("Copy argument fields from the relevant observed record", "Chép tham số từ đúng bản ghi đã tra cứu"),
        "c5-payment-source": ("Use explicitly authorized bank fallback when observed wallet funds are insufficient", "Dùng nguồn ngân hàng đã được yêu cầu cho phép khi số dư ví đã tra cứu không đủ"),
        "c4-phone-digits": ("Ground proposed phone recipients in the explicit current-request digit sequence", "Chép đúng chuỗi số điện thoại trong yêu cầu hiện tại"),
    }
    changes["c6-calendar-reference"] = ("Add visible-clock calendar facts to promoted contact clarification", "Bổ sung bảng ngày/thứ từ thời gian hiển thị trên bản C1")
    changes["c12-appliance-ambiguity"] = ("Clarify a singular stop request with indistinguishable visible running appliances on C1", "Hỏi lại khi yêu cầu dừng một máy chưa xác định rõ giữa các máy đang chạy, trên bản C1")
    changes["c19-partial-capability"] = ("Handle each independent request clause with its available tools on C1", "Xử lý từng phần độc lập của yêu cầu bằng công cụ phù hợp trên nền C1")
    en, vi = changes[args.candidate]
    if args.probe:
        en = "PROBE (not promoted): " + en
        vi = "PROBE (chưa nâng BEST): " + vi
    for language, change in [("en", en), ("vi", vi)]:
        (output / f"description-{language}.txt").write_text(
            f"LifeMate v17: {change}. A152 {gate['score']:.6f}, delta {gate['delta']['delta_points']:+.6f}. "
            "ASR2 ckpt792 + MAIN ckpt200; MMR; FP16; offline; 30s watchdog. "
            "634 ordered unique IDs, actual calls only, zero filled samples. Public pending.\n"
        )
    journal = Path("research/lifemate/public-submissions.md")
    with journal.open("a") as handle:
        handle.write(f"\n| {output.name} | {en}; A152 {gate['score']:.6f} ({gate['delta']['delta_points']:+.6f}) | Validated 634/634; zero fills; user upload pending | `{converted['sha256']}` | Pending |\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
