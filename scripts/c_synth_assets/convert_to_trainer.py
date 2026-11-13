"""Lane C runs this at intake. Holds clean/noisy views under one parent ID."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from synthlib import load_rows, render, write_rows
from validate_synth import check_row


def convert(rows, noisy=False):
    result = []
    for row in rows:
        check_row(row)
        result.append(render(row))
        spoken = [row, *(t for t in row["history"] if t["role"] == "user")]
        if noisy and any(
            t.get("audio_text_asr", t["audio_text"]) != t["audio_text"] for t in spoken
        ):
            result.append(render(row, noisy=True))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input")
    p.add_argument("--output", required=True)
    p.add_argument("--noisy", action="store_true")
    args = p.parse_args()
    rows = convert(load_rows(args.input), args.noisy)
    write_rows(args.output, rows)
    print(f"Converted {len(rows)} trainer rows")


if __name__ == "__main__":
    main()
