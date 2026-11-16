"""Bind the intake source review to retained small evidence, without admitting a job."""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
BUS = ROOT / "outputs/handoff/v22"
EXPORTS = ROOT / ".worktrees/lb/work/v27lb/exports"
TARGET = BUS / "C/v27C-leader-intake-review-v279.json"
JOBS = (
    "v27lb-g1d-final-merge-01",
    "v27lb-g1d-c1440-merge-01",
    "v27lb-soup-g1a-g1b-merge-01",
    "v27lb-g1d-c720-merge-01",
    "v27lb-g1d-c1080-merge-01",
)


def load(path):
    return json.loads(path.read_text())


def sha(path):
    assert path.is_file() and path.stat().st_size < 64 * 2**20
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local(name):
    path = (ROOT / name).resolve()
    assert path.is_relative_to(ROOT)
    return path


assert not TARGET.exists(), "Preserve the completed review"
authority = ROOT / "research/lifemate/codex-v27-single.md"
assert hashlib.md5(authority.read_bytes()).hexdigest() == "d39bdb954c184ad13b90953651b429c0"
doc = ROOT / "work/v27/leader-intake-v279.md"
sources = [line[2:] for line in doc.read_text().splitlines() if line.startswith("- ")]
source_pins = {name: sha(local(name)) for name in sources}
protected = [BUS / name for name in ("LANES.json", "V27B-NOW.md", "PUBLIC.md", "PUBLIC-BUDGET.md")]
protected += [ROOT / "outputs/handoff/kaggle-claims.json"]
before = {str(path.relative_to(ROOT)): sha(path) for path in protected}
rows = []
for job in JOBS:
    folder = EXPORTS / job
    plan = load(folder / "plan.local.json")
    pre = load(folder / "preflight.json")
    prereg = folder / "launch/preregistration.json"
    review_path = local(load(prereg)["checker"]) if prereg.exists() else BUS / f"C/v27C-{job}-plan.json"
    review = load(review_path)
    assert review["verdict"] == "GO" and review["job"] == job
    pins = {}
    for name, key in (("plan.local.json", "plan_sha256"), ("preflight.json", "preflight_sha256"),
                      ("source/release.json", "source_release_sha256"), ("notebook.ipynb", "notebook_sha256")):
        pins[name] = sha(folder / name)
        assert pins[name] == review[key]
    binding_path = local(pre["binding_receipt"])
    binding = load(binding_path)
    assert sha(binding_path) == pre["binding_sha256"]
    assert binding["verdict"] == "GO" and binding["spec"] == plan["spec"]
    assert binding["sha256"] == pre["public_sha256"] == sha(local(binding["file"]))
    assert plan["job"] == job and plan["session"] == "V27LB" and plan["training"] is False
    assert plan["spec"]["alpha"] == 1
    controller = plan["spec"]["controller"]
    assert controller["recover_empty_search"] and controller["date_table"]
    assert controller["max_recovery_calls"] == 3 and not controller["untranslated_fallback"]
    row = {"export_job": job, "public_job": pre["public_job"],
           "public_sha256": pre["public_sha256"], "binding_receipt": pre["binding_receipt"],
           "binding_sha256": sha(binding_path), "plan_checker": str(review_path.relative_to(ROOT)),
           "plan_checker_sha256": sha(review_path), "small_input_pins": pins,
           "state": "PLAN_ONLY", "candidate_approved": False}
    terminal_path = folder / "collected/terminal.json"
    if terminal_path.exists():
        check_path = BUS / f"C/v27C-{job}-export-metadata.json"
        check = load(check_path)
        terminal = load(terminal_path)
        qualified_path = folder / "collected/release/release.json"
        qualified = load(qualified_path)
        assert check["verdict"] == "GO" and check["separate_checker"]
        assert check["job"] == job and check["weights_downloaded"] is False
        assert check["terminal_sha256"] == sha(terminal_path)
        assert check["plan_sha256"] == pins["plan.local.json"]
        assert check["release_sha256"] == sha(qualified_path)
        assert terminal["remote_status"] == "COMPLETE" and terminal["notebook_version"] == 1
        for name, pin in terminal["files_sha256"].items():
            path = (folder / "collected" / name).resolve()
            assert path.is_relative_to((folder / "collected").resolve()) and sha(path) == pin
        assert qualified["reference_public_sha256"] == pre["public_sha256"]
        assert qualified["models"] == check["models"]
        sizes = {model: sum(record["files_bytes"].values()) for model, record in qualified["models"].items()}
        assert sum(sizes.values()) == check["model_bytes"]
        expected = {"release/package/models/" + model + "/" + name: count
                    for model, record in qualified["models"].items() for name, count in record["files_bytes"].items()}
        actual = {name: count for name, count in terminal["remote_files_bytes"].items()
                  if name.startswith("release/package/models/")}
        assert expected == actual
        row.update(state="REMOTE_METADATA_ONLY", model_bytes=sizes,
                   remote_release_sha256=sha(qualified_path), metadata_checker=str(check_path.relative_to(ROOT)),
                   metadata_checker_sha256=sha(check_path))
    rows.append(row)
assert [row["state"] for row in rows] == ["REMOTE_METADATA_ONLY"] * 3 + ["PLAN_ONLY"] * 2
assert before == {str(path.relative_to(ROOT)): sha(path) for path in protected}
assert not load(BUS / "A2B.json").get("final_llm")
free = shutil.disk_usage(ROOT).free / 2**30
assert free >= 80
result = {
    "time": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
    "verdict": "GO", "separate_checker": True,
    "scope": "Existing small-file intake map and source references only; no new export, candidate, launch, local tensor, parity, image or C4 approval.",
    "document": str(doc.relative_to(ROOT)), "document_sha256": sha(doc),
    "source_pins": source_pins, "candidates": rows, "B_state_pins_unchanged": before,
    "LB2A_present": (BUS / "LB2A.json").exists(), "disk_free_gib": free,
    "candidate_approved": False, "generic_ship_route_implemented": False,
    "launch_admitted": False, "models_downloaded": False, "final_llm_selected": False,
    "network_or_Docker_calls": False,
}
with TARGET.open("x") as stream:
    json.dump(result, stream, indent=2)
    stream.write("\n")
print(json.dumps({"receipt": str(TARGET.relative_to(ROOT)), "verdict": "GO",
                  "scope": result["scope"], "candidates": len(rows), "disk_free_gib": free}))
