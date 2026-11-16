"""Repair only undelivered ranking fixtures; retain every other generated row."""

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "scripts")
import c_synth_intake as intake
from c_synth_scenarios import banks_at, enrich_context
from c_synth_tied_choice import make_row
from synthlib import CATALOG, load_rows, write_rows
from v19_program_tasks import blueprints
from validate_synth import worker

source = Path("work/c-synth/c27/sources.jsonl")
destination = Path("work/c-synth/c27-repaired.jsonl")
assert not destination.exists()
banks = banks_at("work/c-synth/c27-banks")
templates = blueprints(CATALOG)
rows = load_rows(source)
changed = []
for index, original in enumerate(rows):
    meta = original["meta"]
    if meta.get("condition_kind") != "observed_secondary_ranking":
        continue
    row = make_row(
        CATALOG, banks, meta["app"], original["id"], meta["seed"], templates,
        case=meta["ranking_case"], known=meta["known_ranking_in_history"],
    )
    enrich_context(row, CATALOG, banks, meta["seed"])
    assert row["audio_text"] == original["audio_text"]
    assert row["context"] == original["context"]
    assert row["history"] == original["history"]
    if "audio_text_asr" in original:
        row["audio_text_asr"] = original["audio_text_asr"]
        row["meta"]["noise"] = copy.deepcopy(meta["noise"])
    checked = worker((row, "teammate"))
    assert checked["pass"], (row["id"], checked)
    rows[index] = row
    changed.append(row["id"])
assert len(changed) == 49
write_rows(destination, rows)
archive = intake.SYNTH / "staged_archive/c27-pre-fixture-repair"
assert not archive.exists()
shutil.move(intake.SYNTH / "staged/c27", archive)
report = {
    "time": intake.now(), "changed_sources": len(changed), "ids": changed,
    "input_sha256": intake.sha(source), "repaired_sha256": intake.sha(destination),
    "reason": "Remove inherited references to replaced candidate IDs before delivery.",
    "wording_history_context_noise": "Unchanged", "replay": "PASS",
    "prior_delivery_modified": False,
}
intake.save(intake.BASE / "C/c13-c27-fixture-repair.json", report)
intake.log("c27 targeted manual review found inherited orphan references in new ranking fixtures. Rebuilt49 undelivered rows; wording/history/context/noise retained. Fresh staging and audit required.")
p = intake.BASE / "C/c13-c27-plan.json"
plan = json.loads(p.read_text())
plan.update(status="RESTAGING_REPAIRED_FIXTURES", input=str(destination), input_sha256=intake.sha(destination))
intake.save(p, plan)
subprocess.run([
    sys.executable, "scripts/c_synth_intake.py", "stage", "--batch", "c27",
    "--input", str(destination), "--sha256", intake.sha(destination), "--jobs", "2",
], check=True)
