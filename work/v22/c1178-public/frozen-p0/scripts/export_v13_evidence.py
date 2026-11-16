"""Export reviewed, hash-pinned v13 metadata without operational data or state."""

import argparse
import hashlib
import json
import re
from pathlib import Path

DOCUMENTS = ("PIPELINE-SPEC.md", "DECISIONS.md", "SOURCES.jsonl")
SOURCE_ID = r"S\d{2,}[a-z]?"
TICKET_FIELDS = (
    "id",
    "title",
    "bet",
    "owner",
    "stage",
    "sources",
    "decision",
    "decided_by",
    "timestamps",
    "dev_a_looks",
)
SOURCE_FIELDS = {
    "id",
    "url",
    "authors_or_org",
    "year",
    "venue_or_type",
    "title",
    "quote",
    "accessed",
    "accessed_date",
    "reliability",
    "scope",
    "claim_scope",
    "limitation",
    "numeric_quote_status",
    "correction",
    "supersedes",
    "cache",
    "cache_sha256",
    "local_evidence",
    "method_evidence",
    "method_url",
    "provenance",
    "provenance_findings",
    "imported_at",
}
FORBIDDEN = re.compile(
    r"(?:(?<![A-Za-z0-9_./-])/(?:Users|home|kaggle|tmp|private|opt|var|etc)/|"
    r"file://|[A-Za-z]:\\\\|"
    r"https?://[^\s/]+@|[?&](?:token|key|signature|credential)=|"
    r"\b(?:hf_|ghp_|github_pat_)[A-Za-z0-9]{12,}|"
    r'"(?:api_key|password|access_token|refresh_token)"\s*:)',
    re.IGNORECASE,
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique)


def encoded(value):
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode()


def safe_text(data):
    if len(data) > 1_000_000 or b"\x00" in data:
        raise ValueError("Only small text metadata is allowed")
    text = data.decode("utf-8")
    if FORBIDDEN.search(text):
        raise ValueError("Metadata contains a local path or credential marker")
    return text


def collect(bus, pins):
    """Read only the named document set and projected ticket fields under a lock."""
    bus = Path(bus).resolve()
    if not set(DOCUMENTS).issubset(pins):
        raise ValueError("Missing required metadata pin")
    files, tickets, originals = {}, [], {}
    for name, expected in sorted(pins.items()):
        if name not in DOCUMENTS and not re.fullmatch(r"tickets/T-\d{3}\.json", name):
            raise ValueError("Unapproved metadata path")
        path = bus / name
        if path.is_symlink() or not path.resolve().is_relative_to(bus):
            raise ValueError("Metadata path escapes bus")
        data = path.read_bytes()
        if sha(data) != expected:
            raise ValueError("Source changed after review; freeze a new plan")
        originals[name] = sha(data)
        if name.startswith("tickets/"):
            ticket = strict_json(data)
            if ticket.get("id") != Path(name).stem:
                raise ValueError("Ticket ID/path mismatch")
            # Never export design/result payloads, inputs, model rows or inboxes.
            tickets.append({key: ticket.get(key) for key in TICKET_FIELDS})
        else:
            safe_text(data)
            files[name] = data
    sources = [
        strict_json(line)
        for line in files["SOURCES.jsonl"].splitlines()
        if line.strip()
    ]
    ids = [source["id"] for source in sources]
    if len(ids) != len(set(ids)) or any(
        not re.fullmatch(SOURCE_ID, sid) for sid in ids
    ):
        raise ValueError("Invalid or duplicate source IDs")
    if any(set(source) - SOURCE_FIELDS for source in sources):
        raise ValueError("Unreviewed source ledger fields")
    references = set()
    for ticket in tickets:
        references.update(ticket["sources"] or [])
    for name in ("PIPELINE-SPEC.md", "DECISIONS.md"):
        references.update(re.findall(r"\b" + SOURCE_ID + r"\b", files[name].decode()))
    if references - set(ids):
        raise ValueError("Unresolved source references")
    files["tickets.json"] = encoded(tickets)
    for data in files.values():
        safe_text(data)
    return files, originals


def export(bus, plan_path, output):
    bus, output = Path(bus), Path(output)
    if output.exists():
        raise ValueError("Preserve the existing snapshot; choose a new directory")
    plan_data = Path(plan_path).read_bytes()
    plan = strict_json(plan_data)
    if set(plan) != {"schema", "created_at", "source_sha256"} or plan["schema"] != 1:
        raise ValueError("Unknown export plan schema")
    safe_text(plan_data)
    lock = bus / ".lockdir"
    lock.mkdir()
    try:
        files, originals = collect(bus, plan["source_sha256"])
        current = {str(p.relative_to(bus)) for p in (bus / "tickets").glob("T-*.json")}
        if current != {p for p in originals if p.startswith("tickets/")}:
            raise ValueError("Ticket membership changed; freeze a new plan")
    finally:
        lock.rmdir()
    manifest = {
        "schema": 1,
        "created_at": plan["created_at"],
        "status": "RESEARCH SNAPSHOT; NOT A LOCKED PIPELINE OR RELEASE APPROVAL",
        "plan_sha256": sha(plan_data),
        "source_sha256": originals,
        "files_sha256": {name: sha(data) for name, data in sorted(files.items())},
        "limitations": "Metadata only; private evidence bodies are not included. Manual disclosure review is required before committing. New live-bus hashes make this snapshot historical.",
    }
    files["manifest.json"] = encoded(manifest)
    files["export-plan.json"] = plan_data
    # Exclusive directory creation never replaces another export. Partial writes
    # remain visible for diagnosis; COMPLETE is published only after every hash.
    output.mkdir(parents=True, exist_ok=False)
    for name, data in sorted(files.items()):
        (output / name).write_bytes(data)
    for name, digest in manifest["files_sha256"].items():
        if sha((output / name).read_bytes()) != digest:
            raise ValueError("Published metadata hash mismatch")
    (output / "COMPLETE").write_text(sha(files["manifest.json"]) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bus", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export(args.bus, args.plan, args.output)
    print(
        json.dumps({"files": len(result["files_sha256"]), "status": result["status"]})
    )
