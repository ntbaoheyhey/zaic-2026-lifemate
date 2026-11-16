"""Assemble a receipt-backed draft; never train, download, archive, or build."""

import ast
import base64
import hashlib
import json
import re
import shlex
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("outputs").resolve().parent
OUT = Path("outputs/handoff/v22/C/reproduction-dossier")
SOURCE_REVIEW = Path("outputs/handoff/v22/C/reproduction-source-review")


def read(name):
    return json.loads((ROOT / name).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(name, value):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        value if isinstance(value, str) else json.dumps(value, indent=2) + "\n"
    )


def copy_pinned(source, stage, pins):
    for name, expected in pins.items():
        source_file = source / name
        if sha(source_file) != expected:
            raise ValueError(f"Source pin mismatch: {stage}/{name}")
        if source_file.suffix not in {".py", ".json", ".ipynb", ".txt", ".md", ".sh"}:
            raise ValueError(f"Unexpected source type: {stage}/{name}")
        # Keep historical LLM snapshots outside the handoff until their strict
        # source scan is resolved. Do not change bytes or weaken the detector.
        target = SOURCE_REVIEW / "stages" / stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source_file.read_bytes())


def training_closure(source, pins):
    pending = [
        "scripts/v22_worker.py",
        "scripts/v22_training.py",
        "scripts/v22_evaluate.py",
    ]
    found = set()
    while pending:
        name = pending.pop()
        if name in found or name not in pins:
            continue
        found.add(name)
        if not name.endswith(".py"):
            continue
        code = (source / name).read_text()
        for node in ast.walk(ast.parse(code)):
            modules = []
            if isinstance(node, ast.Import):
                modules = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
                if node.level:
                    prefix = Path(name).parent
                    for _ in range(node.level - 1):
                        prefix = prefix.parent
                    candidate = str(
                        prefix / ((node.module or "").replace(".", "/") + ".py")
                    )
                    pending.append(candidate)
            for module in modules:
                for prefix in ["scripts/", "src/"]:
                    pending += [
                        prefix + module.replace(".", "/") + ".py",
                        prefix + module.replace(".", "/") + "/__init__.py",
                    ]
        pending += re.findall(r"(?:scripts|src)/[\w/]+\.py", code)
    return {name: pins[name] for name in sorted(found)}


def main():
    stages = []
    old = read("outputs/handoff/v22/training-reproduction-A/llm-fragment.json")
    for stage in old["stages"]:
        source = (
            ROOT / "outputs/handoff/v22/training-reproduction-A/stages" / stage["id"]
        )
        copy_pinned(source, stage["id"], stage["source_files_sha256"])
        config = json.loads((source / "bundle/config.json").read_text())
        stage["training_config"] = {
            k: config[k]
            for k in (
                "rank",
                "learning_rate",
                "epochs",
                "seed",
                "context_limit",
                "base_precision",
                "supervision",
                "compact_json",
                "fit_arm",
                "gradient_accumulation",
                "lora_input_autocast",
            )
            if k in config
        }
        training_path = (
            ROOT / "outputs/kaggle" / stage["id"] / "collected/fit/training.json"
        )
        training = json.loads(training_path.read_text())
        training_pin = stage["output_files_sha256"].get("fit/training.json")
        if training_pin and sha(training_path) != training_pin:
            raise ValueError("Historical training receipt changed: " + stage["id"])
        stage["training_hours"] = training["seconds"] / 3600
        stage["training_receipt_sha256"] = sha(training_path)
        save(
            "receipts/" + stage["id"] + "-training.json",
            {
                "source_sha256": sha(training_path),
                "source": str(training_path.relative_to(ROOT)),
                "training_seconds": training["seconds"],
                "updates": training.get("updates"),
                "config_projection": stage["training_config"],
                "scope": "Recorded process training time, not total account GPU consumption",
            },
        )
        stages.append(stage)
    inflight = read(
        "outputs/handoff/v22/training-reproduction-A/inflight-snapshots.json"
    )
    f5 = next(s for s in inflight["stages"] if s["job"] == "v22a-f5-fri-seg01-r02")
    source = ROOT / "outputs/handoff/v22/training-reproduction-A/stages" / f5["job"]
    plan = json.loads((source / "v22-plan.json").read_text())
    pins = training_closure(source, f5["source_files_sha256"])
    copy_pinned(source, f5["job"], pins)
    copy_pinned(
        source,
        f5["job"],
        {n: sha(source / n) for n in ["notebook.ipynb", "v22-plan.json"]},
    )
    spec = read("work/v23a/a3-public/F5-seg1-c00001646-first-742ac441/spec.json")
    checkpoint = (
        ROOT
        / "outputs/kaggle/v22a-f5-fri-seg01-r02/collected/fit/checkpoints/c00001646/training.json"
    )
    assert sha(checkpoint) == spec["checkpoint_record_sha256"]
    record = json.loads(checkpoint.read_text())
    assert record["adapter_sha256"] == spec["adapter_sha256"]
    save("receipts/f5-checkpoint.json", record)
    save(
        "receipts/f5-training-inputs.json",
        {
            "plan_sha256": sha(source / "v22-plan.json"),
            "arm": plan["config"]["arm"],
            "pool_pins": plan["config"]["pool_pins"],
            "external_assets": plan["external_assets"],
            "adapter_sha256": spec["adapter_sha256"],
            "checkpoint_sha256": sha(checkpoint),
            "parent": plan["init_spec"]["job"],
            "parent_adapter_sha256": plan["init_spec"]["adapter_sha256"],
            "full_source_pins": f5["source_files_sha256"],
            "included_training_import_closure": pins,
        },
    )
    f5stage = {
        "id": f5["job"],
        "component": "llm",
        "seed": 2026,
        "depends_on": [f5["parent"]],
        "source_files_sha256": pins,
        "training_hours": record["state"]["training_seconds"] / 3600,
        "training_config": plan["config"]["arm"],
        "commands": [
            [
                "python",
                "-c",
                "import json; n=json.load(open('notebook.ipynb')); exec(''.join(n['cells'][0]['source']))",
            ]
        ],
        "resources": [
            {
                "url": "https://www.kaggle.com/datasets/" + slug,
                "revision": "OPEN: exact version receipt required; asset SHA256 pins retained",
                "files_sha256": {},
                "membership_status": "OPEN: asset hashes are pinned in receipts/f5-training-inputs.json; dataset membership is not inferred",
            }
            for slug in f5["datasets"]
        ],
        "packages": f5["packages"],
    }
    stages.append(f5stage)
    asr_stage_records = []
    for job in ["v23b-wpl-all-pilot-01", "v23b-wpl-all-continue-01"]:
        notebook_path = (
            ROOT / ".worktrees/ship/kaggle/jobs" / job / "kernel/notebook.ipynb"
        )
        notebook = json.loads(notebook_path.read_text())
        code = "\n".join("".join(c.get("source", [])) for c in notebook["cells"])
        literal = {}
        for node in ast.parse(code).body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in {"plan", "sources"}:
                    literal[name] = ast.literal_eval(node.value)
        for name, encoded in literal["sources"].items():
            raw = base64.b64decode(encoded, validate=True)
            assert (
                hashlib.sha256(raw).hexdigest()
                == literal["plan"]["source_sha256"][name]
            )
            target = OUT / "stages" / job / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        # Monitoring scores are omitted from this training-only projection.
        stageplan = {
            k: v
            for k, v in literal["plan"].items()
            if k
            not in {
                "public_score",
                "latency_estimate",
                "latency_incomplete_oom_samples",
            }
        }
        save(f"stages/{job}/training-plan.json", stageplan)
        metadata = json.loads(
            notebook_path.with_name("kernel-metadata.json").read_text()
        )
        asr_stage_records.append(
            {
                "id": job,
                "seed": 2026,
                "notebook_sha256": sha(notebook_path),
                "original_kernel": "https://www.kaggle.com/code/" + metadata["id"],
                "kernel_version": "OPEN: archived version receipt required",
                "datasets": metadata["dataset_sources"],
                "source_files_sha256": literal["plan"]["source_sha256"],
            }
        )
    asr = read("outputs/handoff/v22/asr-final-wpl-all-epoch4.json")
    save(
        "receipts/asr-chain.json",
        {
            "stages": asr_stage_records,
            **{
                k: asr[k]
                for k in [
                    "repo",
                    "revision",
                    "licence",
                    "release_date",
                    "files_sha256",
                    "files_bytes",
                    "train_clips",
                    "training_receipts_sha256",
                ]
            },
        },
    )
    collected = ROOT / "outputs/kaggle/v23b-wpl-all-continue-01/collected"
    for name in [
        "wpl-initial/identity.json",
        "wpl-initial/stage-complete.json",
        "wpl-continuation/identity.json",
        "wpl-continuation/complete.json",
    ]:
        save("receipts/" + name, json.loads((collected / name).read_text()))
    save(
        "chain.json",
        {
            "status": "draft",
            "created": datetime.now(timezone.utc).isoformat(),
            "llm_stages": stages,
            "asr_stages": asr_stage_records,
            "inference_adapter_sha256": spec["adapter_sha256"],
            "inference_asr_sha256": asr["files_sha256"],
            "training_data_embedded": False,
            "weights_embedded": False,
        },
    )
    datasets = read("outputs/handoff/v22/datasets-crossfit-01/datasets.json")
    pool_receipts = []
    for name, expected in plan["config"]["pool_pins"].items():
        pool = datasets["pools"][name]
        path = ROOT / pool["training"]
        assert sha(path) == expected
        text = path.read_text()
        values = [json.loads(s) for s in text.splitlines()]
        pool_receipts.append(
            {
                "pool": name,
                "path": pool["training"],
                "sha256": expected,
                "rows": len(values),
                "test_id_occurrences": len(re.findall(r"(?:public|private)_\d+", text)),
                "kinds": pool.get("kinds"),
                "provenance": "datasets-crossfit-01/datasets.json",
            }
        )
    synth = read("outputs/handoff/v22/C2A.json")["synth_batches"]
    save(
        "receipts/training-input-audit.json",
        {
            "f5_pools": pool_receipts,
            "synthetic_batches_not_in_S1": [
                {
                    k: b.get(k)
                    for k in ["batch", "rows", "sha256", "leak_check", "audit", "time"]
                }
                for b in synth
            ],
            "hard_examples_in_S1": False,
            "C_synthetic_batches_in_S1": 0,
        },
    )
    llm = read("outputs/release/v22-solution1/context/release.json")["models"]["llm"]
    save(
        "README.md",
        f"""# LifeMate reproduction dossier — draft

This partial draft describes F5-c1646 alpha1 plus W-PL all5036 epoch4. It is a receipt-based description, not a completed reproduction run. See OPEN-ITEMS.md before sealing. The final Monday stack is not yet known. ASR training source is included; historical LLM source remains outside this handoff pending its strict source scan. Do not treat this folder as complete training_code yet.

Speech recognition produces Vietnamese transcripts for the current utterance and audio history. A native tool-calling LLM receives the supplied app catalog and conversation, proposes calls, executes them through one supplied ToolEnv per sample, then consumes tool results. The output contains actual calls and the environment state hash. Inference is offline with deterministic greedy decoding, at most 10 steps and 256 generated tokens per step; context limit 16384. B must verify the production 30-second watchdog and notebook/CLI parity on the frozen source.

| Component | Base revision | Recorded release date | Licence | Inference parameters |
|---|---|---|---|---:|
| Qwen/Qwen3-4B-Instruct-2507 | {llm["revision"]} | {llm["release_date"]} | {llm["licence"]} | 4,411,424,256 after untied merge |
| vinai/PhoWhisper-large | {asr["revision"]} | {asr["release_date"]} | {asr["licence"]} | 1,543,304,960 |

Total: 5,954,729,216. The old release manifest supplies the LLM base eligibility record only; its old C2 merged weight hashes are not this F5 model. New merged F5 hashes remain B's deliverable.

LLM adaptation uses rank64 LoRA, I13 followed by five C2 segments, then the F5 segment documented in LLM-CHAIN.md. F5 uses learning rate 5e-5, gradient accumulation 2, warmup ratio 0.03, seed2026 and the pinned crossfit noisy pool. The selected checkpoint has seen1646 sources,819 completed updates,823 attempted updates,4 skips and {record["state"]["training_seconds"] / 3600:.6f} training hours. The raw training record is authoritative; the inference spec's inherited skipped_steps=3 describes its parent and must not replace this value.

F5's nominal epoch has1899 GOLD_ALL,1545 NOISY_ALL,450 program replay and250 masked train-derived rows (4144 total). Program replay is10.86% of the nominal epoch; that is not a measurement of the selected partial epoch's realised mix. REPLAY_PUBLIC is a historical pool name for program-invented tasks, not test examples. C's later synthetic batches contribute zero rows to this S1 checkpoint. They generate executable programs on invented states, solve/replay with ToolEnv, render wording banks, and apply ASR-confusion noise derived from train clips only. If a later SYNTH model ships, add its exact sampled batch and row pins and measured share.

All training data and base-model weights are remote resources; only source code, settings and provenance receipts belong in training_code. Download and verify the pinned resources in DOWNLOADS.md. Keep private Kaggle resources shared with the Zalo AI Challenge 2026 group and immutable after the deadline. No upload or access change was performed by C.

Vietnamese summary: Hồ sơ nháp ghi chuỗi F5-c1646 và W-PL bốn epoch; có mã ASR, seed, hash và nguồn tải. Mã LLM chờ xử lý kiểm tra nguồn; chưa chứng nhận tái huấn luyện hay thời gian Docker.
""",
    )
    lines = [
        "# LLM chain",
        "",
        "Recorded order on the original pinned GPU/software environment. Commands below document the original stage notebooks; C has not run training. LLM source snapshots are not in this partial handoff: the strict source scan flags common train/catalog vocabulary in inherited inference modules. Resolve OPEN-ITEMS.md before installing those original sources. No matched text is reproduced here.",
        "",
    ]
    for stage in stages:
        lines += [
            "## " + stage["id"],
            "",
            "Parent: "
            + ", ".join(stage.get("depends_on", []))
            + ". Seed: "
            + str(stage["seed"])
            + ".",
            "Observed training hours: "
            + str(
                stage.get(
                    "training_hours",
                    "OPEN; request original run receipt, do not substitute a budget",
                )
            )
            + ".",
            "Recorded configuration: `"
            + json.dumps(stage["training_config"], sort_keys=True)
            + "`.",
            "",
            "```sh",
            "cd stages/" + stage["id"],
        ]
        lines += [shlex.join(c) for c in stage.get("commands", [])]
        lines += [
            "```",
            "",
            "These commands require the original pinned stage directory; it is not included in this partial draft. Exact source, output and resource hashes are in chain.json.",
            "",
        ]
    lines += [
        "Select F5 checkpoint c00001646 with adapter_model SHA256 "
        + spec["adapter_sha256"]["adapter_model.safetensors"]
        + ". Merge alpha1 using the recorded untied merge path. B supplies the new merged-model hash manifest; do not reuse the old C2 export."
    ]
    save("LLM-CHAIN.md", "\n".join(lines) + "\n")
    save(
        "ASR-CHAIN.md",
        """# ASR chain

Start from the pinned original PhoWhisper-large revision in receipts/asr-chain.json. The all-clips pilot starts an eight-epoch scheduler but intentionally stops the initial phase after epoch1. The continuation first resumes the interrupted pilot exactly, then starts epochs2–4 from epoch1 weights with a fresh Adafactor optimizer and fresh945-update linear schedule (10% warmup). Learning rate1e-5, batch1, effective batch16, single T4, seed2026, all5036 training clips, train-only speed augmentation. The534 development clips are now in-sample: the final-fit CER is not held-out evidence.

The pilot reached step166/cursor2656; the continuation receipts record four completed epochs. Its epochs2–4 training elapsed16328.728641 seconds. The continuation job receipt records5.406519 GPU hours including the remainder of phase1 and overhead. Exact pilot GPU hours remain open.

Run the original pinned notebooks in order: v23b-wpl-all-pilot-01, v23b-wpl-all-continue-01, then v23b-wpl-all-export-02. Original notebook URLs and hashes, and decoded byte-verified source files, are retained. For an equivalent training-only driver after mounting the exact original resources, from each ASR stage directory:

```sh
PYTHONPATH=scripts:src python -c 'import json; from pathlib import Path; from v23_asr_wpl_worker import run; run(json.load(open("training-plan.json")), Path.cwd())'
```

The training-plan projection removes monitoring scores only; original notebook SHA256 identifies the complete executed source. This wrapper has not been GPU-reproduced. Export merges no adapters: W-PL is a full fine-tune, exported as FP16 model.safetensors with SHA256742ac441db0460e21715b5590a45bfc03087c6587fed1a8012373d49f8532db6. Exact export source/version/base-download hash receipts remain open with B.
""",
    )
    downloads = [
        "# Downloads and immutability",
        "",
        "All resource hashes below are from retained receipts. A URL without an exact version is explicitly OPEN. Do not use the newest version by default. Share private resources with the competition group; keep them immutable after the deadline.",
        "",
    ]
    for stage in stages:
        downloads += ["## " + stage["id"], ""]
        for resource in stage.get("resources", []):
            downloads += [
                "- " + resource["url"] + " — revision: " + str(resource.get("revision"))
            ]
            downloads += [
                "  - `" + n + "`: `" + h + "`"
                for n, h in resource.get("files_sha256", {}).items()
            ]
        downloads += [""]
    downloads += [
        "## ASR",
        "",
        "- https://huggingface.co/"
        + asr["repo"]
        + "/tree/"
        + asr["revision"]
        + " — base file SHA256 manifest OPEN.",
        "- https://www.kaggle.com/datasets/"
        + asr["dataset_slug"]
        + "/versions/"
        + str(asr["dataset_version"])
        + " — final inference export; file hashes in receipts/asr-chain.json.",
        "- https://www.kaggle.com/datasets/khanhvyk/v22b-asr-whisper-small-01-input — exact version OPEN; clips manifest SHA256a2a8a8e0bb1db0031ed1b3b9b00432c0a5f4ebc6acc41b17326f0ba026d42981; manifest.json SHA25680d726bf7545746945d078a83711b7c359997426b8fc33bb0ee56a292622988c.",
    ]
    save("DOWNLOADS.md", "\n".join(downloads) + "\n")
    save(
        "NO-TEST-DATA.md",
        """# Training data provenance

receipts/training-input-audit.json records all four exact F5 pool hashes, row counts and direct test-ID scan counts. The selected NOISY_ALL is the crossfit pool with SHA256de39420bc81a3a70155cb1954b016e21a61690b6e7a4221838213353d97f182f; the current mutable datasets.json points to a later W-PM pool and must not replace it. GOLD_ALL and masked replay originate from the official labelled train split. Program replay uses invented task states and solvers. Pool names are not evidence of test use.

The ASR receipts verify4502 ASR_TRAIN plus534 ASR_DEV audio hashes, all from the official train split. All5036 enter the final fit. No public/private test audio is used in training.

Later C batches are enumerated with row counts, SHA256, manual audit and strict leak receipts. They are not part of the S1 F5 recipe. Historical exclusions remain authoritative. No hard examples are used by this checkpoint; a later child requires its own exact input receipt.

Older I13/C2 per-input lineage and leak receipts remain an open verification item. A test-ID scan alone is not a proof that no wording leaked. The strict C checker is run separately before handing over this dossier; its scope is explicitly the handed-over source/documents. No inference fixture, public prediction or public transcript is a training input.
""",
    )
    save(
        "SEEDS.md",
        """# Seeds and decoding

I13, C2, F5, and the W-PL fit use seed2026. The earlier LLM source-order seed is v20-g0 as recorded in chain.json. F5 shuffles each epoch with random.Random(f"2026:{epoch}") after deterministic replay sampling. ASR uses NumPy seed2026, Python2026+rank, and torch2026; rank0 is the only GPU process. Exact resume restores Python/CPU/CUDA RNG and optimizer state; the approved W-PL phase transition deliberately resets optimizer/scheduler.

Inference seed2026; do_sample=false, num_beams=1, no sampling temperature. Prefix cache resets per sample. CuDNN deterministic mode is enabled and benchmarking disabled by the release seeding function. Bitwise results across GPU/library changes are not asserted. CPU-stub determinism is measured separately and does not prove real-GPU determinism.
""",
    )
    save(
        "OPEN-ITEMS.md",
        """# Open items before final dossier

- A: exact version numbers and membership map for all five F5 input datasets, plus original per-input leakage receipts for each I13/C2 stage. File SHA256 pins and measured training hours are already retained.
- A: confirm final Monday LLM chain, hard-example/synthetic input pins and actual mixture share if it differs from S1.
- B: exact ASR input/kernel versions, original PhoWhisper base-file hash manifest, pilot measured GPU hours and complete export-source/reproduction receipt.
- B: new F5 merged weight hashes, exact merge command and release manifest; frozen-source fixes, notebook/CLI parity, and production hardware timing remain separate gates.
- A: historical LLM source scan is blocked on 70 copied files (10 inference modules across seven stages). There are zero detected test IDs, zero public-exclusive six-grams, and zero public-exclusive listening phrases; the strict code policy rejects even train/catalog vocabulary overlap. Supply the original provenance review and a complete training source handoff that passes the unchanged guard. C retained the byte-pinned snapshots outside this dossier and did not rewrite them or exempt the matches.
- Local draft: only the ASR source snapshots are included. Historical LLM code remains outside the handoff pending the item above. Source hashes and download references are retained; training commands have not been re-executed. This is a partial dossier, not a complete runnable training_code tree.
""",
    )
    manifest = {
        str(p.relative_to(OUT)): sha(p)
        for p in OUT.rglob("*")
        if p.is_file() and p.name != "FILES.json"
    }
    save("FILES.json", manifest)
    print(
        json.dumps(
            {
                "status": "draft",
                "files": len(manifest),
                "bytes": sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()),
                "llm_stages": len(stages),
            }
        )
    )


if __name__ == "__main__":
    main()
