"""Convert internal predictions without replaying calls or changing their content."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from submission_format import check_prediction, public_inputs, read_rows, validate_rows


def convert(predictions, public_ids, spec, catalog, initial_hash):
    expected, by_id = set(public_ids), {}
    for row in predictions:
        if set(row) != {"id", "tool_calls", "state_hash"}:
            raise ValueError("unexpected internal prediction fields")
        selected = {key: row[key] for key in spec["fields"]}
        check_prediction(selected, spec, catalog)
        ident = row["id"]
        if ident not in expected or ident in by_id:
            raise ValueError("unknown or duplicate prediction ID")
        by_id[ident] = selected
    result, missing = [], 0
    for ident in public_ids:
        if ident in by_id:
            result.append(by_id[ident])
        else:
            missing += 1
            row = {"id": ident, "tool_calls": []}
            if "state_hash" in spec["fields"]:
                row["state_hash"] = initial_hash(ident)
            result.append(row)
    validate_rows(result, public_ids, spec, catalog)
    return result, missing


def verify_unstarted_fill_proof(predictions, rows, root):
    """Only fill outside a completed source selection, never interrupted attempts."""
    predictions = Path(predictions)
    meta_path = predictions.with_suffix(".run.json")
    traces_path = predictions.with_suffix(".traces.jsonl")
    if not meta_path.is_file() or not traces_path.is_file():
        raise ValueError(
            "missing predictions require completed run.json and paired traces; unattempted IDs cannot be assumed"
        )
    meta = json.loads(meta_path.read_text())
    ids = [row.get("id") for row in rows]
    if not all(isinstance(ident, str) for ident in ids):
        raise ValueError("invalid source prediction IDs")
    selection = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    dataset = Path(root) / "public_test/public_test.jsonl"
    if (
        meta.get("status") != "complete"
        or meta.get("config", {}).get("split") != "public_test"
        or meta.get("samples") != len(rows)
        or meta.get("selection_sha256") != selection
        or meta.get("dataset_sha256")
        != hashlib.sha256(dataset.read_bytes()).hexdigest()
    ):
        raise ValueError(
            "source run is incomplete or its selection/provenance does not prove missing IDs were unattempted"
        )
    traces = read_rows(traces_path)
    if [trace.get("id") for trace in traces] != ids:
        raise ValueError("source run lacks paired completed traces")
    for row, trace in zip(rows, traces, strict=True):
        count = trace.get("executed_call_count")
        if count is not None and count != len(row.get("tool_calls", [])):
            raise ValueError("source prediction omits actual calls")


def make_submission(predictions, output, root, sample=None):
    output = Path(output)
    if output.exists():
        raise ValueError("output exists; never overwrite a submission")
    ids, spec, catalog = public_inputs(root, sample)
    source_rows = read_rows(predictions)
    observed = {row.get("id") for row in source_rows if isinstance(row.get("id"), str)}
    if set(ids) - observed:
        verify_unstarted_fill_proof(predictions, source_rows, root)
    runtime = None

    def initial_hash(ident):
        nonlocal runtime
        from lifemate.data import load_runtime

        if runtime is None:
            runtime = load_runtime(root, "public_test")
        env = runtime.ToolEnv("public_test", ident, root=Path(root))
        return env.get_state_hash()

    rows, missing = convert(source_rows, ids, spec, catalog, initial_hash)
    payload = "".join(
        json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows
    ).encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    result = validate_rows(read_rows(output), ids, spec, catalog)
    return {
        **result,
        "do_nothing_fills": missing,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    parser.add_argument("--sample")
    args = parser.parse_args()
    try:
        result = make_submission(args.predictions, args.output, args.root, args.sample)
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(
            json.dumps(
                {"status": "FAIL", "first_error": str(error)}, ensure_ascii=False
            )
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
