"""Attach an immutable rewarded mix after the measured R and K-P1 decisions."""

from __future__ import annotations

import copy
import json

from v22_training import epoch_rows, sha
from v25_rft_mix import indexed
from v25_score_cards import verdict


def attach(plan, files, directory, reward_gate, kp1):
    report = json.loads((directory / "report.json").read_text())
    gate = json.loads((reward_gate / "report.json").read_text())
    card_measurement = json.loads(kp1.read_text())
    card_gate = verdict(card_measurement["panels"])
    cards = plan["tool_cards"] if card_gate.get("value") == "pass" else None
    if (
        report["status"] != "RFT_MIX_READY_FOR_LEAK_SCAN_AND_REVIEW"
        or report["training_authorized"] is not False
        or report["rows"] != 2 * report["weighted_rft_rows"]
        or report["normal_rows"] != report["weighted_rft_rows"]
        or report["weighted_rft_rows"] != gate["weighted_rft_rows"]
        or report["seed"] != 2026
        or gate["metric"] != "R_fixable_gate"
        or gate["training_authorized"] is not True
        or gate["verdict"] != "pass"
        or gate["summary"]["fixable"] < 300
        or gate["weighted_rft_rows"] < 3 * gate["summary"]["fixable"]
        or report["input_pins"]["gate"] != sha(reward_gate / "report.json")
        or report["input_pins"]["kp1"] != sha(kp1)
        or card_gate["status"] != "COMPLETE"
        or card_measurement["gate"] != card_gate
        or card_measurement["score_on"] != "Mac CPU"
        or (card_gate.get("value") == "pass" and not cards)
        or report["template_sha256"] != plan["template_sha256"]
        or report["cards_sha256"] != (cards["sha256"] if cards else None)
        or report["card_dropout"] != (0.3 if cards else None)
        or (cards and card_measurement["cards_sha256"] != cards["sha256"])
    ):
        raise ValueError("R1 mix differs from its measured reward or card decision")
    required = {"training.jsonl", "messages.jsonl", "ancestry.jsonl", "rendered-5.json"}
    if set(report["files_sha256"]) != required:
        raise ValueError("Require all immutable mixed-pack artifacts")
    for name, pin in report["files_sha256"].items():
        if sha(directory / name) != pin:
            raise ValueError("Rewarded mixed-pack artifact changed")
    rows = indexed(directory / "training.jsonl")
    messages = indexed(directory / "messages.jsonl")
    ancestry = [
        json.loads(line)
        for line in (directory / "ancestry.jsonl").read_text().splitlines()
    ]
    if (
        len(rows) != report["rows"]
        or len(ancestry) != len(rows)
        or set(messages) != set(rows)
        or [row["id"] for row in ancestry] != list(rows)
        or any(
            messages[key]["parent_id"] != row["parent_id"] for key, row in rows.items()
        )
        or any(row["dataset"] != "RFT_MIX" for row in rows.values())
        or sum(row["kind"] == "rewarded" for row in ancestry)
        != report["weighted_rft_rows"]
        or sum(row["kind"] == "normal" for row in ancestry) != report["normal_rows"]
    ):
        raise ValueError("Rewarded mixed-pack row identity or 1:1 ratio changed")
    config = copy.deepcopy(plan["config"])
    payloads = dict(files)
    for path in config["pools"].values():
        payloads.pop(path)
    name = "data/rft-mix.jsonl"
    payloads[name] = (directory / "training.jsonl").read_bytes()
    config["pools"] = {"RFT_MIX": name}
    config["pool_pins"] = {"RFT_MIX": report["files_sha256"]["training.jsonl"]}
    config["arm"].update(datasets={"RFT_MIX": len(rows)}, paired_rft=True)
    config["tool_cards"] = cards
    pools = {"RFT_MIX": list(rows.values())}
    epoch_rows(config["arm"], pools, 0, set())
    return config, payloads, pools, cards
