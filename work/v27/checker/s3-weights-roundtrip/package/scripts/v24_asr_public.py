"""Replace only ASR assets in an already verified, frozen public inference plan."""

import base64
import copy
import hashlib
import json
from pathlib import PurePosixPath


def replace_asr(plan, candidate, metadata, *, job):
    if plan.get("training") is not False or plan.get("promotion") is not False:
        raise ValueError("Require a nontraining, nonpromotion inference plan")
    count = candidate["parameters_conservative"]
    if type(count) is not int or not 0 < count < 6_000_000_000 - 4_411_424_256:
        raise ValueError("Conservative LLM plus ASR must remain below six billion")
    pins = candidate["files_sha256"]
    if "config.json" not in pins or not any(n.endswith(".safetensors") for n in pins):
        raise ValueError("Require a pinned inference model")
    if any(PurePosixPath(n).name != n or n in {".", ".."} for n in pins):
        raise ValueError("ASR export names must be flat and contained")
    result = copy.deepcopy(plan)

    def put(name, raw):
        result["files"][name] = base64.b64encode(raw).decode()
        result["pins"][name] = hashlib.sha256(raw).hexdigest()

    old_spec = json.loads(base64.b64decode(plan["files"]["spec.json"], validate=True))
    if old_spec.get("alpha") != 1 or old_spec.get("adapter_directory") != "checkpoints/c00001646/adapter":
        raise ValueError("Require the fixed F5-c1646 alpha-one comparator")
    spec = {**old_spec, "asr_sha256": pins}
    put("spec.json", (json.dumps(spec, indent=2) + "\n").encode())
    reference = json.loads(base64.b64decode(plan["files"]["reference.json"], validate=True))
    reference.update(asr_name=candidate["name"], spec_sha256=result["pins"]["spec.json"],
                     fit_receipt=hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest())
    put("reference.json", (json.dumps(reference, indent=2) + "\n").encode())
    for name in list(result["files"]):
        if name.startswith("asr/") and name.removeprefix("asr/") not in pins:
            del result["files"][name]
            del result["pins"][name]
    for name, pin in pins.items():
        if name.endswith(".safetensors"):
            continue
        raw = metadata[name]
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("ASR metadata differs from the verified export")
        put("asr/" + name, raw)
    result["job"] = job
    return result


def delta(before, after):
    """Transport small changed metadata while reusing the existing private input."""
    changes = {}
    for section in ("files", "pins"):
        changes[section] = {k: v for k, v in after[section].items()
                            if before[section].get(k) != v}
        changes[section + "_removed"] = sorted(set(before[section]) - set(after[section]))
    changes["job"] = after["job"]
    if any(k.startswith(("scripts/", "src/"))
           for k in set(changes["pins"]) | set(changes["pins_removed"])):
        raise ValueError("An ASR asset swap cannot change frozen inference source")
    return changes
