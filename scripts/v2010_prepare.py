"""Derive stability arms from the retained G1 manifest without new examples."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
from pathlib import Path

from v18_function_mask import (
    META,
    rename_annotations,
    rename_schema,
    rename_values,
    replace_identifiers,
)
from v208_prepare import seal
from v2010_stable import AUTHORIZATION, CAPS, GUARD, recipe


def unmask(row):
    result = copy.deepcopy(row)
    if not result.get("function_masked"):
        return result
    mapping = result.pop("mask_mapping")
    tools = {v: k for k, v in mapping["tools"].items()}
    apps = {v: k for k, v in mapping["apps"].items()}
    schemas = {
        t["function"]["name"]: copy.deepcopy(t["function"]) for t in result["tools"]
    }
    params = {
        mapping["tools"][name]: {v: k for k, v in names.items()}
        for name, names in mapping["parameters"].items()
    }
    for message in result["messages"]:
        for call in message.get("tool_calls", []):
            action = call["function"]
            old = action["name"]
            if old in schemas:
                action["arguments"] = rename_values(
                    action.get("arguments", {}), schemas[old]["parameters"], params[old]
                )
                action["name"] = tools[old]
                if old == META:
                    referred = action["arguments"]["tool_name"]
                    action["arguments"]["tool_name"] = tools.get(referred, referred)
                    action["arguments"]["params"] = [
                        params.get(referred, {}).get(p, p)
                        for p in action["arguments"]["params"]
                    ]
        if message.get("role") == "tool":
            message["name"] = tools.get(message.get("name"), message.get("name"))
        elif isinstance(message.get("content"), str):
            message["content"] = replace_identifiers(
                message["content"], {**apps, **tools}
            )
    for tool in result["tools"]:
        spec = tool["function"]
        old = spec["name"]
        spec["name"] = tools[old]
        spec["parameters"] = rename_schema(spec["parameters"], params[old])
        tool["function"] = rename_annotations(spec, {**tools, **params[old]})
    result["tools"].sort(key=lambda t: t["function"]["name"])
    result["function_masked"] = False
    return result


def select_rows(rows, arm):
    if arm == "S3":
        return [unmask(r) for r in rows if r["kind"] in {"gold", "B1", "B6"}]
    if arm == "S4":
        ranked = sorted(
            (r["id"] for r in rows),
            key=lambda sid: hashlib.sha256(("v20-g1-mask:" + sid).encode()).hexdigest(),
        )
        keep = set(ranked[: round(len(rows) * 0.1)])
        return [copy.deepcopy(r) if r["id"] in keep else unmask(r) for r in rows]
    return copy.deepcopy(rows)


def prepare(repo, arm, output, *, i13_verdict=None):
    repo, output = Path(repo), Path(output)
    if output.exists():
        raise ValueError("Never overwrite an existing stability attempt")
    parent = json.loads((repo / "kaggle/jobs/v20-g1-b-02/plan.local.json").read_text())
    decode = lambda name: base64.b64decode(parent["files"][name])
    rows = select_rows(
        [json.loads(line) for line in decode("bundle/messages.jsonl").splitlines()], arm
    )
    data = b"".join(json.dumps(r, ensure_ascii=False).encode() + b"\n" for r in rows)
    cfg = json.loads(decode("bundle/config.json"))
    cfg.update(
        job=output.name,
        authorization=AUTHORIZATION,
        fit_arm=arm,
        epochs=2,
        learning_rate=5e-5 if arm == "S2" else 1e-4,
        gradient_accumulation=1 if arm == "S2" and i13_verdict == "PASS" else 16,
        warmup_ratio=0.05,
        grad_clip=1.0,
        collapse_guard=GUARD,
        attempt_cap_seconds=CAPS[arm],
        hard_wall_seconds=12600,
        source_ids=[r["id"] for r in rows],
        messages_sha256=hashlib.sha256(data).hexdigest(),
    )
    if arm == "S2":
        if i13_verdict not in {"PASS", "FAIL", "INCOMPLETE"}:
            raise ValueError("S2 requires the actual terminal I13 verdict")
        verdict_path = repo / "outputs/handoff/v20/i13-lr-b-01-verdict/report.json"
        actual = json.loads(verdict_path.read_text())
        if actual["status"] != i13_verdict or actual["job"] != "v20-i13-lr-b-01":
            raise ValueError("S2 must use the saved I13 verdict")
        cfg["i13_verdict"] = i13_verdict
    recipe(cfg, rows)
    files = {
        name: (repo / name).read_bytes()
        for name in parent["files"]
        if name.startswith(("scripts/", "src/"))
    }
    for module in (
        "v2010_stable",
        "v2010_runtime",
        "v208_cache_probe",
        "v208_merge_probe",
        "v20_model_download",
    ):
        name = "scripts/" + module + ".py"
        files[name] = (repo / name).read_bytes()
    files["bundle/config.json"] = json.dumps(cfg).encode()
    files["bundle/messages.jsonl"] = data
    # Reuse the original fixed H50 input, hash-select20 once for every arm.
    pilot = json.loads(
        (repo / "kaggle/jobs/v20-i13-lr-b-01/plan.local.json").read_text()
    )
    ef = {
        k: base64.b64decode(v)
        for k, v in pilot["files"].items()
        if k.startswith("bundle/evaluation/")
    }
    ec = json.loads(ef["bundle/evaluation/config.json"])
    ids = sorted(
        ec["panels"]["h50"],
        key=lambda sid: hashlib.sha256(("v20.9-guard:" + sid).encode()).hexdigest(),
    )[:20]
    ec["panels"] = {"h20": ids}
    ec["initial_state_hashes"] = {sid: ec["initial_state_hashes"][sid] for sid in ids}
    for name, content in ef.items():
        if (
            "/train_environment/" in name
            and name.split("/train_environment/")[1].split("/")[0] not in ids
        ):
            continue
        if name.endswith("data/train/train.jsonl"):
            indexed = {r["id"]: r for r in map(json.loads, content.splitlines())}
            content = b"".join(json.dumps(indexed[sid]).encode() + b"\n" for sid in ids)
        if name == "bundle/evaluation/config.json":
            content = json.dumps(ec).encode()
        files[name] = content
    plan = {
        k: copy.deepcopy(parent[k]) for k in ("model", "template_sha256", "packages")
    }
    plan.update(
        job=output.name,
        phase="G1",
        hard_wall_seconds=12600,
        training_seconds=11000,
        stability_segment=True,
        files={k: base64.b64encode(v).decode() for k, v in files.items()},
        pins={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
    )
    return seal(plan, (repo / "scripts/v20_g0_worker.py").read_bytes(), output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--arm", choices=CAPS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--i13-verdict", choices=("PASS", "FAIL", "INCOMPLETE"))
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(args.repo, args.arm, args.output, i13_verdict=args.i13_verdict)
        )
    )


if __name__ == "__main__":
    main()
