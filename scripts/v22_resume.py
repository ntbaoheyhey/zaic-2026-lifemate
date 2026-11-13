"""Verify an exact v22 continuation without downloading its tensor payloads."""

import json
from pathlib import Path

from v22_training import resumed_state, sha


def locate_resume(input_root, contract, config):
    candidates = [
        p
        for p in Path(input_root).rglob("resume-receipt.json")
        if sha(p) == contract["receipt_sha256"]
    ]
    if len(candidates) != 1:
        raise ValueError("Require one retained exact-resume receipt")
    path = candidates[0]
    receipt = json.loads(path.read_text())
    resumed_state(
        config, {"fingerprint": receipt["fingerprint"], **receipt["next_position"]}
    )
    if receipt["next_position"] != contract["next_position"]:
        raise ValueError("Continuation source cursor changed")
    root = path.parent.resolve()
    for name, expected in receipt["files_sha256"].items():
        value = (root / name).resolve()
        if (
            not value.is_relative_to(root)
            or not value.is_file()
            or sha(value) != expected
        ):
            raise ValueError("Continuation adapter, optimizer or RNG receipt changed")
    return root
