"""Stage hash-bound controller config in a new, unqualified release source."""

import argparse
import copy
import json
import shutil
from pathlib import Path

from v20_g1_evaluate import verify_files
from v24_release_prepare import digest, safe_name
from v26_release_config import CONFIG_PATH, configuration

from lifemate.run_io import atomic_json


def stage_config(source, output, config):
    """Copy pinned source only; weights and D's freeze are separate intakes.

    The caller supplies D's selected config, or an explicitly all-off proof
    config. This function selects no defaults and never changes its input tree.
    """
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists() or output.is_relative_to(source):
        raise ValueError("Never overwrite or nest a staged release")
    release = json.loads((source / "release.json").read_text())
    if release.get("status") != "source-only" or "models" in release:
        raise ValueError("Stage config before model qualification or sealing")
    if "controller_config" in release or CONFIG_PATH in release["source_sha256"]:
        raise ValueError("Preserve the existing config; stage a fresh source instead")
    if (
        not isinstance(config, dict)
        or set(config) != {"format", "flags", "max_recovery_calls", "weights"}
        or config["format"] != "v26-controller"
    ):
        raise ValueError("Unsupported controller config format")
    config = configuration(config["flags"], config["weights"],
                           max_recovery_calls=config["max_recovery_calls"])
    for name in release["source_sha256"]:
        safe_name(name)
        if not (source / name).resolve().is_relative_to(source):
            raise ValueError("Pinned source escapes its release")
    verify_files(source, release["source_sha256"])
    if "Dockerfile" not in release["source_sha256"]:
        raise ValueError("Require the pinned source Dockerfile")
    dockerfile = (source / "Dockerfile").read_text()
    marker = "COPY package/ package/\n"
    if dockerfile.count(marker) != 1:
        raise ValueError("Require the reviewed S1 package copy instruction")
    copies = [(CONFIG_PATH, CONFIG_PATH)]
    if 'COPY ["Dockerfile", "Dockerfile"]' not in dockerfile:
        copies.append(("Dockerfile", "Dockerfile"))
    for relative in config["weights"].values():
        if Path(relative).parts[0] != "package":
            copies.append((relative + "/", relative + "/"))
    instructions = "".join("COPY " + json.dumps(pair) + "\n" for pair in copies)
    dockerfile = dockerfile.replace(marker, marker + instructions)
    result = copy.deepcopy(release)
    output.mkdir(parents=True)
    for name in release["source_sha256"]:
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, target)
    (output / "Dockerfile").write_text(dockerfile)
    atomic_json(output / CONFIG_PATH, config)
    result["controller_config"] = CONFIG_PATH
    result["source_sha256"].update({
        name: digest(output / name) for name in (CONFIG_PATH, "Dockerfile")
    })
    atomic_json(output / "release.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    result = stage_config(args.source, args.output, json.loads(args.config.read_text()))
    print(json.dumps({
        "status": result["status"], "source_files": len(result["source_sha256"]),
        "controller_config": result["controller_config"],
        "config_sha256": result["source_sha256"][CONFIG_PATH],
        "model_weights_copied": False, "GPU_parity_measured": False,
    }))


if __name__ == "__main__":
    main()
