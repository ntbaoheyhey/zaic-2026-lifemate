"""Validate public submission bytes, coverage, calls and sample-derived schema."""

import argparse
import json
import os

from submission_format import public_inputs, read_rows, trace_timeouts, validate_rows


def validate(submission, root, sample=None, traces=None):
    ids, spec, catalog = public_inputs(root, sample)
    result = validate_rows(read_rows(submission), ids, spec, catalog)
    result["timeouts"] = trace_timeouts(traces, ids)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission", required=True)
    parser.add_argument(
        "--root",
        default=os.getenv("LIFEMATE_DATA_ROOT"),
        required=not bool(os.getenv("LIFEMATE_DATA_ROOT")),
    )
    parser.add_argument("--sample")
    parser.add_argument("--traces")
    args = parser.parse_args()
    try:
        result = validate(args.submission, args.root, args.sample, args.traces)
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
