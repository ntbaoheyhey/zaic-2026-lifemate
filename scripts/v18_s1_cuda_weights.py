"""Pinned weight candidates for private CUDA S1; no training or weight export."""

import json
from pathlib import Path

from v18_s1_score import digest


def verified_plan(path, main):
    plan = json.loads(Path(path).read_text())
    export = json.loads((main / "run.json").read_text())
    if (
        plan.get("evaluation_only") is not True
        or plan.get("variant")
        not in {"base", "a035", "a050", "a070", "a085", "soup", "t1"}
        or plan.get("main_export_sha256") != digest(main / "run.json")
        or plan.get("base_model") != export["base_model"]
        or plan.get("base_revision") != export["base_revision"]
    ):
        raise ValueError("Candidate differs from the frozen S1 model contract")
    required = {"base"}
    if plan["variant"] == "soup":
        required.add("second")
    if plan["variant"] == "t1":
        required.add("adapter")
    if set(plan["sources"]) != required:
        raise ValueError("Candidate weight sources differ")
    for role, spec in plan["sources"].items():
        files = spec["files_sha256"]
        if not files or (
            role != "adapter" and not any(n.endswith(".safetensors") for n in files)
        ):
            raise ValueError("Missing weight provenance")
        for name, expected in files.items():
            if Path(name).name != name or digest(Path(spec["path"]) / name) != expected:
                raise ValueError("Candidate source hash differs")
    if plan["variant"] == "t1":
        folder = Path(plan["sources"]["adapter"]["path"])
        record = json.loads((folder / "progress.json").read_text())
        config = record["provenance"]["config"]
        if (
            config["id"] != "T1-pilot"
            or config["model"]["revision"] != plan["base_revision"]
            or record["progress"]["optimizer_updates"] != plan["step"]
            or config["provenance"]["pairs_sha256"] != plan["training_data_sha256"]
            or config["expected_modules"] != 124
        ):
            raise ValueError("T1 checkpoint provenance differs")
    return {**plan, "main_path": str(main), "plan_sha256": digest(path)}


def apply_candidate(backend, plan):
    import torch
    from wiseft_audio import TensorMixer

    torch.set_num_threads(4)
    paths = {"main": plan["main_path"]}
    paths.update({k: v["path"] for k, v in plan["sources"].items() if k != "adapter"})
    mixer = TensorMixer(backend.model, paths)
    try:
        mixer.apply("base" if plan["variant"] == "t1" else plan["variant"])
    finally:
        mixer.stack.close()
    if plan["variant"] == "t1":
        from export_selected_llm_lora import merge_verified
        from peft import PeftModel

        folder = Path(plan["sources"]["adapter"]["path"])
        device = backend.model.device
        model = PeftModel.from_pretrained(
            backend.model.to("cpu"), folder, is_trainable=False
        )
        backend.model, _ = merge_verified(model, folder, 124)
        backend.model.to(device)
        backend.model.eval()
        backend.model.config.use_cache = True
    if sum(p.numel() for p in backend.model.parameters()) != mixer.count:
        raise ValueError("Candidate changed parameter count")
