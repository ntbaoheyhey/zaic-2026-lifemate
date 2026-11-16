"""Verify an exact v22 continuation without downloading its tensor payloads."""

import json
import shutil
from pathlib import Path

from v22_training import fingerprint, sha


def locate_resume(input_root, contract, config, *, flat_destination=None):
    candidates = [
        p
        for p in Path(input_root).rglob("resume-receipt.json")
        if sha(p) == contract["receipt_sha256"]
    ]
    if len(candidates) != 1:
        raise ValueError("Require one retained exact-resume receipt")
    path = candidates[0]
    receipt = json.loads(path.read_text())
    # The original sealed trainer predates noisy/synthetic pool transitions.
    # Its unchanged-data resumes need only the original fingerprint contract.
    if receipt["fingerprint"] != fingerprint(config["arm"], config["pool_pins"]):
        try:
            from v22_training import resumed_state
        except ImportError:
            raise ValueError(
                "Exact resume requires the same arm and input hashes"
            ) from None
        resumed_state(
            config, {"fingerprint": receipt["fingerprint"], **receipt["next_position"]}
        )
    if receipt["next_position"] != contract["next_position"]:
        raise ValueError("Continuation source cursor changed")
    root = path.parent.resolve()
    flattened = not (root / "adapter/adapter_config.json").is_file()
    copies = {}
    for name, expected in receipt["files_sha256"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Continuation path escapes its retained source")
        value = (root / name).resolve()
        if flattened and flat_destination is not None:
            value = (root / Path(name).name).resolve()
        if (
            not value.is_relative_to(root)
            or not value.is_file()
            or sha(value) != expected
        ):
            raise ValueError("Continuation adapter, optimizer or RNG receipt changed")
        copies[name] = (value, expected)
    if flattened and flat_destination is not None:
        destination = Path(flat_destination).resolve()
        if destination.is_relative_to(Path(input_root).resolve()):
            raise ValueError("Continuation staging must be outside immutable inputs")
        copies["resume-receipt.json"] = (path, contract["receipt_sha256"])
        destination.mkdir(parents=True, exist_ok=False)
        for name, (source, expected) in copies.items():
            target = (destination / name).resolve()
            if not target.is_relative_to(destination):
                raise ValueError("Continuation path escapes staging")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if sha(target) != expected:
                raise ValueError("Continuation changed during reconstruction")
        return destination
    return root
