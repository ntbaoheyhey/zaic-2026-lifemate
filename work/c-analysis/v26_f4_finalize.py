"""Prepare the retained F4 dossier without executing model or training code."""

import argparse
import ast
import base64
import hashlib
import json
import re
import sys
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(value, bytes):
        path.write_bytes(value)
    elif isinstance(value, str):
        path.write_text(value)
    else:
        path.write_text(json.dumps(value, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--dossier", type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.dossier.resolve()
    h = root / "outputs/handoff/v22"
    now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()
    d = load(out / "reproduction.draft.json")
    assert len(d["stages"]) == 12
    stage_map = {s["id"]: s for s in d["stages"]}
    merge = stage_map["v26b-f4-merge-01"]
    source = root / ".worktrees/ship/work/v26b/f4-weights-preparation/source"
    release_path = root / "outputs/release/v26-s2-pre/weights-export-context/release.json"
    release = load(release_path)
    assert sha(release_path) == "acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0"
    versions_path = h / "C/v26-f4-remote-versions.json"
    assert sha(versions_path) == "ce7bd7983bf17039e29f8c19dcef6358fc96071f8dab32efeefec5d9d9871ac2"
    versions = load(versions_path)
    write(out / "receipts/f4-resource-versions.json", versions_path.read_bytes())
    indexed = {r["url"]: r for r in versions["resources"]}
    for s in d["stages"]:
        for r in s["resources"]:
            if r["revision"] is None:
                observed = indexed[r["url"]]
                assert observed["is_private"] and observed["remote_current_version"] == 1
                assert [v["version"] for v in observed["remote_versions"]] == [1]
                r["revision"] = "1"
                r["url"] += "/versions/1"
                r["version_receipt"] = "receipts/f4-resource-versions.json"
    shared_path = h / "A-source-provenance/f5-input-versions.json"
    shared = load(shared_path)
    shared_items = next(v for v in shared.values() if isinstance(v, list))
    selected_shared = [r for r in shared_items if "/v22a-wave1-" in r["url"]]
    assert len(selected_shared) == 3
    write(out / "receipts/shared-wave1-resource-versions.json", {
        "source_sha256": sha(shared_path),
        "resources": selected_shared,
        "scope": "Only the unchanged original wave1 code, evaluation and pools metadata are reused; F5-specific resources are excluded.",
    })
    for job in ("v22a-f4-fri-seg01", "v22a-f4-seg02-r02"):
        p = out / "receipts" / job / "input-membership.json"
        m = load(p)
        m["status"] = "PASS_ORIGINAL_LOCAL_MEMBERSHIP_AND_RECORDED_VERSIONS"
        m["version_receipts"] = ["receipts/f4-resource-versions.json", "receipts/shared-wave1-resource-versions.json"]
        write(p, m)

    nb_path = out / "receipts/f4-merge-notebook.ipynb"
    nb = load(nb_path)
    tree = ast.parse("".join(nb["cells"][0]["source"]))
    payload = plan = None
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        names = {t.id for t in node.targets if isinstance(t, ast.Name)}
        if "payload" in names:
            encoded = next(n.value for n in ast.walk(node.value) if isinstance(n, ast.Constant) and isinstance(n.value, str))
            payload = json.loads(zlib.decompress(base64.b64decode(encoded)))
        if "plan" in names:
            plan = ast.literal_eval(node.value)
    assert payload and plan and plan["mode"] == "merge" and plan["training"] is False
    baseline_path = root / ".worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib"
    assert sha(baseline_path) == payload["baseline_plan_sha256"]
    baseline = json.loads(zlib.decompress(baseline_path.read_bytes()))
    sr = json.loads(payload["release"])
    assert payload["release"].encode() == (source / "release.json").read_bytes()
    reconstructed = {}
    for name, pin in sr["source_sha256"].items():
        if name in payload["overrides"]:
            raw = payload["overrides"][name].encode()
        else:
            key = name.removeprefix("package/")
            raw = base64.b64decode(baseline["files"][key], validate=True)
            assert hashlib.sha256(raw).hexdigest() == baseline["pins"][key]
        assert hashlib.sha256(raw).hexdigest() == pin == sha(source / name)
        reconstructed[name] = pin
    assert len(reconstructed) == 474

    admission_path = root / ".worktrees/ship/work/v26b/f4-weights-preparation/admission-precheck.json"
    admission = load(admission_path)
    resources = []
    for item in admission["dependencies"]:
        md = item["metadata"]
        assert item["readable_private"] and md["isPrivate"] and md["currentVersionNumber"] == 1
        resources.append({
            "kind": item["kind"], "ref": item["ref"], "revision": "1",
            "is_private": True, "observed_at": admission["time"],
            "recorded_versions": [v["versionNumber"] for v in md.get("versions", [])],
        })
    assert len(resources) == 3
    parent = stage_map["v22a-f4-seg02-r02"]
    additions = [
        {"url": "https://www.kaggle.com/datasets/" + resources[0]["ref"] + "/versions/1", "revision": "1", "files_sha256": {payload["baseline_plan_name"]: payload["baseline_plan_sha256"]}, "instructions": "Mount version 1 under /kaggle/input. The original bootstrap reads only the code files and pins from this historical input archive; no evaluation data is copied into this dossier or used for training."},
        {"url": "https://www.kaggle.com/datasets/" + resources[1]["ref"] + "/versions/1", "revision": "1", "files_sha256": release["models"]["asr"]["files_sha256"], "instructions": "Mount the unchanged WPL all5036 epoch4 inference export. The worker locates and verifies the complete six-file hash map; file paths are relative to its model directory."},
        {"url": "https://www.kaggle.com/code/" + resources[2]["ref"], "revision": "1", "files_sha256": parent["output_files_sha256"], "instructions": "Mount the original completed F4 continuation output, including fit/checkpoints/c00006188. The selected training record, adapter and provenance hashes must match the plan."},
    ]
    merge["resources"] = merge["resources"][:1] + additions
    write(out / "receipts/f4-merge-resource-binding.json", {
        "time": now, "status": "PASS_RETAINED_VERSION_AND_EXECUTED_MEMBERSHIP_BINDING",
        "admission_receipt_sha256": sha(admission_path), "resources": resources,
        "baseline_plan_sha256": payload["baseline_plan_sha256"],
        "source_release_sha256": sha(source / "release.json"),
        "source_files_reconstructed": len(reconstructed), "source_files_sha256": reconstructed,
        "notebook_sha256": sha(nb_path), "parent_training_sha256": plan["spec"]["checkpoint_record_sha256"],
        "adapter_sha256": plan["spec"]["adapter_sha256"], "asr_sha256": plan["asr"]["files_sha256"],
        "metadata_method": "Original B launch-admission read-only metadata retained before the executed merge. C's later metadata request for the source dataset returned 403; C made no permission changes or retries with alternate credentials.",
        "membership_method": "C expanded the pinned existing source archive in memory and applied original notebook overrides, matching all 474 executed source pins. Parent and ASR maps match the executed merge and independent exported-model rehash.",
        "training_data_or_predictions_embedded": False,
    })
    merge["recorded_worker_argv"] = merge["commands"][0]
    merge["controlled_worker_environment"] = merge["environment"]
    merge["environment"] = {}
    write(out / "stages" / merge["id"] / "original-notebook.ipynb", nb_path.read_bytes())
    merge["source_files_sha256"]["original-notebook.ipynb"] = sha(nb_path)
    merge["included_source_files"] = len(merge["source_files_sha256"])
    merge["commands"] = [["python", "-c", "import json; n=json.load(open('original-notebook.ipynb')); exec(''.join(n['cells'][0]['source']))"]]
    merge["original_notebook_launch_commands"] = merge["commands"]
    merge["setup_instructions"] = "Use a fresh original Kaggle T4 runtime with the three private version-1 inputs and the pinned base model. Run the included original-notebook.ipynb bootstrap from this stage. It reconstructs and verifies the original source root, including Dockerfile, before running the worker. Dockerfile.txt retains identical source bytes for the source-format validator; no manual renaming is needed when using the bootstrap. Original source pins are in receipts/f4-merge-verification.json."
    merge["original_notebook_setup"] = merge["setup_instructions"]
    merge["environment_limit"] = "The bootstrap installs the release's pinned packages, then sets the recorded worker environment. It computes worker_seconds from the 3600-second wall cap and bootstrap elapsed time. That numeric dynamic value was not separately logged; the recorded algorithm and actual worker argv are retained without inventing a budget. This is the executed model merge only; final controller integration and runtime qualification remain separate."
    merge["packages"] = {**sr["packages"], **sr["tooling_packages"]}
    merge["resource_binding_receipt"] = "receipts/f4-merge-resource-binding.json"
    merge["output_files_sha256"] = {"release/package/models/" + k + "/" + n: p for k, m in release["models"].items() for n, p in m["files_sha256"].items()}
    merge["output_files_bytes"] = {"release/package/models/" + k + "/" + n: p for k, m in release["models"].items() for n, p in m["files_bytes"].items()}
    model_audit_path = Path(__file__).parent / "v26-f4-model-hashes.json"
    audit = load(model_audit_path)
    assert audit["status"] == "PASS_EXACT_EXPORTED_MODEL_BYTES" and len(audit["files"]) == 16
    for item in audit["files"]:
        model = release["models"][item["component"]]
        assert item["sha256"] == model["files_sha256"][item["name"]]
        assert item["bytes"] == model["files_bytes"][item["name"]]
    write(out / "receipts/f4-exported-model-rehash.json", model_audit_path.read_bytes())

    replay = load(h / "A/g1/replay-v1/replay-report.json")
    for job in ("v22a-f4-fri-seg01", "v22a-f4-seg02-r02"):
        pins = load(out / "receipts" / job / "input-membership.json")["pool_pins"]
        assert pins == {k: v["training_sha256"] for k, v in replay["pools"].items()}
    write(out / "receipts/f4-pool-binding.json", {
        "status": "PASS_ORIGINAL_F4_POOL_HASHES", "source_report_sha256": sha(h / "A/g1/replay-v1/replay-report.json"),
        "parent_plan_sha256": replay["parent_plan_sha256"], "pool_pins": pins,
        "nominal_epoch_counts": replay["by_pool"], "nominal_epoch_total": sum(replay["by_pool"].values()),
        "noisy_origin": "Original Zipformer train transcripts; this is not the later F5 cross-fit noisy pool.",
        "program_replay_origin": "REPLAY_PUBLIC is the historical name for original invented program replay, not public-test examples.",
        "replayed_prefix_scope": "The retained C replay-prefix check covers 1820 selected rows and 5036 train clips only; it does not establish new execution proof for every row in both F4 training segments.",
        "scope": "Exact original pool and token bindings; no new synthesis, training, data transformation or claimed complete retraining.",
    })
    write(out / "receipts/f4-source-review.json", {
        "status": "PENDING_FINAL_DOCUMENT_SCAN", "scope": "Exact original source and inherited source-origin evidence; no S2 runtime qualification.",
    })
    d.update(status="EXACT_CHAIN_READY_FOR_FINAL_DOCUMENT_SCAN", unresolved_fields=["Final document/source scan"], complete_attachable=False)
    d["export_release_sha256"] = sha(release_path)
    d["model_bytes_review_receipt"] = "receipts/f4-exported-model-rehash.json"
    d["resource_versions_receipt"] = "receipts/f4-resource-versions.json"
    d["source_snapshot_note"] = "Original executed source bytes are preserved. The added original merge notebook supplies the reproducible bootstrap. Audit receipts and documentation are delivered separately and are not executed training source."
    write(out / "reproduction.json", d)
    write(out / "reproduction.draft.json", d)
    sys.path[:0] = [str(root / ".worktrees/ship/scripts"), str(root / ".worktrees/ship/src")]
    from v22_release_reproduction import instructions, validate
    validate(d, release)
    write(out / "COMMANDS.md", instructions(d))
    write(out / "README.md", """# LifeMate F4 reproduction dossier for S2-pre

This private dossier records the selected F4-c6188 alpha1 and unchanged WPL all5036 epoch4 inference weights. Its 12 ordered stages contain 1203 exact original source/configuration files, including the executed merge notebook. The selected export release SHA256 is acc50b85529feff6f6eb59546c400f058b15b44555e73ee949cf2d4917fd97c0. C independently rehashed all 16 exported model files (11,924,776,957 bytes) without loading a model.

The chain is I13, five C2 segments, F4 Friday c00003216, F4 continuation retry c00006188, three unchanged WPL training/export stages, and the executed F4 merge. Only common ancestry and byte-identical WPL/source-origin evidence are reused from the completed S1 dossier. F5 training, S1 GPU parity, S1 seal and S1 tar GO are not evidence for this S2-pre candidate.

Read LLM-CHAIN.md for the exact continuation state, DOWNLOADS.md for resource handling, and COMMANDS.md for the recorded bootstrap commands. reproduction.json is the validator-compatible descriptor; reproduction.draft.json is an identical compatibility copy. receipts/ contains the source, resource, checkpoint and merge proofs. FILES.json and manifest.json bind the delivered bytes; neither index hashes itself.

| Component | Pinned base revision | Recorded release | Licence | Conservative inference parameters |
|---|---|---|---|---:|
| Qwen/Qwen3-4B-Instruct-2507 | cdbee75f17c01a7cc42f958dc650907174af0554 | 2025-08-05 | Apache-2.0 | 4,411,424,256 |
| vinai/PhoWhisper-large | b9136a44b5f2ca664bd0b8f74baecf1715f6eeeb | 2023-12-19 | bsd-3-clause | 1,543,304,960 |

The total conservative count is 5,954,729,216. These are retained release/eligibility records, not a new upstream model inspection. The ASR inference file map is exactly the cleared WPL all5036 epoch4 export. F4 uses the original Zipformer train-transcript noisy pool; do not substitute F5's later cross-fit pool. C's later synthetic batches contribute no rows to this selected F4 checkpoint. The historical REPLAY_PUBLIC name denotes invented program replay. receipts/f4-pool-binding.json records the original pool pins and the limited scope of the retained replay-prefix proof.

The raw lexical scan and the source-origin decision are separate. Exact inherited findings remain recorded as raw FAIL; none is silently removed or relabelled. Raw public wording stays in C's private analysis quarantine. Source-content clearance does not certify a model rerun, final controller, GPU parity, watchdog, image contents or tar.

No training, model load, GPU job, resource upload or access change was performed to prepare this dossier. The final controller and config are still B/D integration work. Packaging, source validation, both required GPU proofs, sealing and C's exact tar review remain separate.

Delivery note: scripts/v22_release_reproduction.py attach() copies the stage sources and generates README.md, but it does not copy arbitrary receipts or supporting documentation. B must also copy the dossier's supporting files into training_code, preserve their relative paths, add their hashes to the release source manifest, and verify every manifest.json entry before freezing the new S2 context. See ATTACHMENT.md. Do not attach to, overwrite or requalify the sealed S1 context.
""")
    write(out / "LLM-CHAIN.md", """# Exact selected LLM chain

The descriptor includes original I13 and all five C2 stage snapshots, retained training receipts and parent adapter bindings. Their existing source-origin and input-membership checks are independently hash-verified in receipts/common-ancestry-reverification.json and receipts/inherited/.

| F4 stage | Selected checkpoint | Sources seen | Completed / attempted updates | Skips | Epoch / cursor | Cumulative training seconds |
|---|---|---:|---|---:|---|---:|
| v22a-f4-fri-seg01 | c00003216 | 3216 | 801 / 804 | 3 | 0 / 3216 | 38932.092742571 |
| v22a-f4-seg02-r02 | c00006188 | 6188 | 1544 / 1547 | 3 | 1 / 2044 | 77866.80216312999 |

The first job ended remotely ERROR while retaining its valid selected segment checkpoint. The intervening v22a-f4-seg02 attempt failed on an unavailable resumed_state import before any training/checkpoint output; it is not a trained ancestor. The retry used the exact c00003216 transfer. Its resume SHA256 is 4a8f2e1d6863d2a4005c29e0d6dbc4408809a5821c5a23daff5d1e1ef80241e9 and the shared training fingerprint is e88f98d3ab63e877ab401509fe23e714b7713d646757275378bb2f3813a04b92. Optimizer and RNG state are hash-bound by the retained resume receipt; C did not load them.

The continuation adds 2972 sources. The actual planned update count changed from 2072 to 3108; retain this scheduler change when reproducing the original runs. Both stages use learning rate 2.5e-5, gradient accumulation 4, warmup ratio 0.03 and seed 2026. Their nominal epoch has 1899 GOLD, 1545 NOISY, 450 invented program replay and 250 masked replay rows (4144 total). Nominal counts are not measured realised shares for the selected partial second epoch.

The selected final receipt SHA256 is e3802522fd441856392e90767d650b452fdaa7337df7ebb3b95d50d0a561fe27; the final resume SHA256 is 1e47d69d09a998673bf3f9f68ff8324b8c50cb547e956df2ffe1c2d51921af38. The selected adapter weight SHA256 is ac5154b1dd4355e95606e4525019235a06af068519a2fe1a949c0553e70c3296. epoch_end=false and final_all_data=true are both true of the recorded selection; do not describe c6188 as an epoch-end checkpoint.

The continuation plan SHA256 is 964ddfb1e76a8837e0640e0cbe5b5052a8c59df5584df2cdd2f2a56e24e12182. The original continuation notebook was reconstructed by changing only three hash literals in the retained bootstrap. Its complete SHA256 matches the original launch receipt: 08584a96713ec2a3900a928da8d1a697a72773a503d2c03fc26d2c9e0097941f. The included source closure and all 1326 initial / 1325 continuation expanded input pins were matched in memory to the original executed input provenance; datasets were not copied here.

The executed v26b-f4-merge-01 uses alpha 1 and the pinned FP16 Qwen base, with the recorded untied merge preserving the input embeddings. Historical MLX model identifiers are configuration metadata, not the GPU training base. The bootstrap, child argv, package pins and dynamic wall-budget algorithm are recorded; numeric elapsed-time-dependent child budgets were not separately logged and are not invented here. This dossier describes retained runs; no fresh deterministic reproduction has been demonstrated.
""")
    write(out / "DOWNLOADS.md", """# Pinned resources

Use the resource URLs, revisions and file hash maps in reproduction.json and the per-stage commands in COMMANDS.md. Download only the specified versions; reject every mismatched SHA256. Training reproduction may require Internet access to obtain pinned base weights and packages. Inference must remain offline.

The five F4-specific datasets were observed privately at sole version 1 through C's read-only metadata requests. The three shared wave1 resources retain their original version-1 metadata and local uploaded-membership hashes. Every control/source archive and expanded training input is bound by the two input-membership receipts. The resume transfer's eight flattened files are matched to its parent checkpoint pins. Base-model revisions are immutable upstream commit IDs.

For the executed merge, B's retained admission receipt observes version 1 for the source archive, unchanged WPL export and F4 continuation output. C independently reconstructs the 474 original source files from the exact p0-plan.zlib and notebook overrides. The historical source-dataset name includes F5; only its code container is reused. Its data payload is not copied into this dossier or used for training. The original notebook creates the original Dockerfile name automatically; Dockerfile.txt in the snapshot is only a validator-compatible filename with identical bytes.

Private Kaggle resources require access for the Zalo AI Challenge 2026 group. Keep them private and share the required originals with that group; no access change is performed by C. An unchanged completed checkpoint may be used to avoid rerunning its documented ancestors, provided all pinned receipt and model bytes match. Do not substitute an unpinned latest version, a later noisy pool or a later checkpoint.

Supporting receipts contain hashes and generic findings. Some inherited receipts cite historical repository/quarantine locations as audit citations; those raw materials are not embedded and are not runtime or reproduction-command dependencies. All dossier-relative references used by reproduction.json and these documents are delivered in this directory.
""")
    write(out / "ATTACHMENT.md", """# Attachment contract for B

This dossier is for a fresh unsealed S2 context with exactly the inference model maps in reproduction.json. It grants no controller, parity, image or tar approval. Keep S1 unchanged.

1. Validate the descriptor against the new context's release.json with scripts/v22_release_reproduction.py validate(). Independently verify every descriptor stage source and every manifest.json file hash before copying.
2. Call the existing attach() on the fresh S2 context only. This copies stage sources, writes reproduction.json and generates a README from the stage commands.
3. Copy all remaining files from this dossier into training_code at the same relative paths, including receipts/, README.md, COMMANDS.md, LLM-CHAIN.md, DOWNLOADS.md, ATTACHMENT.md, FILES.json, manifest.json and reproduction.draft.json. Replace only attach()'s generated README with this dossier's README. Do not replace existing sealed snapshots.
4. Add every copied file hash to release.source_sha256, then run verify(). Check that every manifest.json entry matches the attached bytes, every declared source hash matches, both model maps match, and all dossier-relative references resolve.
5. Continue the required final source/config integration, full tests/Ruff, GPU proofs and sealing. Request C's exact tar review on the resulting tar. This source/provenance attachment must not import S1 qualification evidence.

The copying contract is necessary because attach() intentionally transports only stage sources and its generated descriptor/README. A successful call alone does not prove the supporting receipts were delivered.
""")
    missing = []
    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        elif isinstance(value, str):
            for name in re.findall(r"receipts/[A-Za-z0-9_./-]+\.(?:json|ipynb|md)", value):
                if not (out / name).is_file():
                    missing.append(name)
    walk(d)
    assert not missing, missing
    for s in d["stages"]:
        for name, pin in s["source_files_sha256"].items():
            assert sha(out / "stages" / s["id"] / name) == pin
    print(json.dumps({"status": d["status"], "stages": len(d["stages"]), "source_files": sum(len(s["source_files_sha256"]) for s in d["stages"]), "missing_references": missing, "model_loaded": False}))


if __name__ == "__main__":
    main()
