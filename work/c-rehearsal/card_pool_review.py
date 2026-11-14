"""Independently verify card-only changes in pinned training pools on CPU."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import re
from itertools import zip_longest
from pathlib import Path


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    with Path(path).open() as stream:
        for line in stream:
            yield json.loads(line)


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_sha(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def expected_tools(original, cards, key, seed, dropout):
    result = copy.deepcopy(original)
    index = {(c["tool"], c["schema_sha256"]): c for c in cards}
    for tool in result:
        function = tool["function"]
        digest = canonical_sha(function.get("parameters", {}))
        card = index.get((function["name"], digest))
        if card is None:
            continue
        raw = json.dumps([seed, key, function["name"], digest]).encode()
        draw = int.from_bytes(hashlib.sha256(raw).digest()[:8], "big") / 2**64
        if draw < dropout:
            continue
        targets = [(function, card["text"])] + [
            (function["parameters"]["properties"][name], text)
            for name, text in card["params"].items()
        ]
        for target, text in targets:
            if text:
                prefix = target.get("description", "")
                target["description"] = prefix + ("\n" if prefix else "") + text
    return result


def split_tools(text):
    matches = list(re.finditer(r"\n<tools>\n(.*?)\n</tools>", text, re.DOTALL))
    require(len(matches) == 1, "Expected exactly one schema block")
    match = matches[0]
    return (
        text[: match.start(1)],
        [json.loads(line) for line in match[1].splitlines()],
        text[match.end(1) :],
    )


def targets(row):
    require(len(row["input_ids"]) == len(row["labels"]), "Loss-mask length mismatch")
    require(
        all(
            label in (-100, token)
            for token, label in zip(row["input_ids"], row["labels"])
        ),
        "Label differs from its input token",
    )
    return [label for label in row["labels"] if label != -100]


def verify_pair(parent, candidate, parent_text, candidate_text, cards, pool, report):
    require(parent["id"] == candidate["id"], "Row order or identity changed")
    require(targets(parent) == targets(candidate), "Supervised target changed")
    offset = len(candidate["input_ids"]) - len(parent["input_ids"])
    require(
        [i + offset for i, label in enumerate(parent["labels"]) if label != -100]
        == [i for i, label in enumerate(candidate["labels"]) if label != -100],
        "Supervised token positions changed beyond the schema-length offset",
    )
    require(
        [
            {k: v + offset if k in {"start", "end"} else v for k, v in span.items()}
            for span in parent["spans"]
        ]
        == candidate["spans"],
        "Supervised spans changed beyond the schema-length offset",
    )
    excluded = {"input_ids", "labels", "spans", "text"}
    require(
        {k: v for k, v in parent.items() if k not in excluded}
        == {k: v for k, v in candidate.items() if k not in excluded},
        "Source metadata or supervision policy changed",
    )
    require(
        [s["message_index"] for s in parent["spans"]]
        == [s["message_index"] for s in candidate["spans"]],
        "Supervised message identity changed",
    )
    require(len(candidate["input_ids"]) <= 16384, "Context limit exceeded")
    before_prefix, before_tools, before_suffix = split_tools(parent_text)
    after_prefix, after_tools, after_suffix = split_tools(candidate_text)
    require(
        (before_prefix, before_suffix) == (after_prefix, after_suffix),
        "Text outside tool documentation changed",
    )
    require(
        after_tools
        == expected_tools(
            before_tools,
            cards,
            pool + ":" + parent["id"],
            report["dropout_seed"],
            report["dropout"],
        ),
        "Unexpected schema, card content or dropout selection",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repo",
        "pack",
        "report-sha256",
        "cards",
        "decoded",
        "tokenizer",
        "output",
    ):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    repo, pack, out = Path(args.repo), Path(args.pack), Path(args.output)
    require(
        sha(pack / "report.json") == args.report_sha256, "Request report pin changed"
    )
    report = json.loads((pack / "report.json").read_text())
    require(sha(args.cards) == report["cards_sha256"], "Card pin changed")
    cards = json.loads(Path(args.cards).read_text())
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    require(
        hashlib.sha256(tokenizer.chat_template.encode()).hexdigest()
        == report["template_sha256"],
        "Native template pin changed",
    )
    out.mkdir(parents=True, exist_ok=False)
    summary = {
        "report_sha256": args.report_sha256,
        "cards_sha256": report["cards_sha256"],
        "dropout": report["dropout"],
        "seed": report["dropout_seed"],
        "scope": "Pinned parent equality and allowed cards only; no leak verdict implied",
        "pools": {},
    }
    audit = []
    for pool, info in report["pools"].items():
        source = repo / info["source_messages"]
        parent_path = source.with_name("training.jsonl")
        candidate_path = pack / info["training"]
        decoded_path = Path(args.decoded) / (pool + ".decoded.jsonl")
        require(
            sha(source) == info["source_messages_sha256"], "Source message pin changed"
        )
        require(
            sha(parent_path) == info["source_training_sha256"],
            "Parent token pin changed",
        )
        require(
            sha(candidate_path) == info["training_sha256"],
            "Candidate token pin changed",
        )
        sources = {r["id"]: r for r in rows(source)}
        require(len(sources) == info["rows"], "Duplicate source or incorrect count")
        chosen = set(random.Random(2026).sample(sorted(sources), 4))
        seen, maximum = set(), 0
        for parent, candidate, decoded in zip_longest(
            rows(parent_path), rows(candidate_path), rows(decoded_path)
        ):
            require(None not in (parent, candidate, decoded), "Unequal row counts")
            identity = parent["id"]
            require(
                identity in sources and identity not in seen,
                "Missing or duplicate source",
            )
            require(
                not re.search(r"(?:public|private)_\d+", identity), "Test source ID"
            )
            parent_text = tokenizer.decode(
                parent["input_ids"], skip_special_tokens=False
            )
            candidate_text = tokenizer.decode(
                candidate["input_ids"], skip_special_tokens=False
            )
            require(
                decoded == {"id": identity, "text": candidate_text},
                "Decoded scan input differs",
            )
            verify_pair(
                parent, candidate, parent_text, candidate_text, cards, pool, report
            )
            seen.add(identity)
            maximum = max(maximum, len(candidate["input_ids"]))
            if identity in chosen:
                source_row = sources[identity]
                audit.append(
                    {
                        "pool": pool,
                        "id": identity,
                        "source_parent": source_row.get("parent_id"),
                        "kind": source_row.get("kind"),
                        "first_current_message": source_row.get(
                            "first_current_message"
                        ),
                        "messages": source_row["messages"],
                        "tools": source_row["tools"],
                        "target_text": tokenizer.decode(
                            targets(candidate), skip_special_tokens=False
                        ),
                        "parent_equality": "pass",
                        "cards_only": "pass",
                        "tokens": len(candidate["input_ids"]),
                    }
                )
        require(seen == sources.keys(), "Source coverage differs")
        summary["pools"][pool] = {
            "rows": len(seen),
            "max_tokens": maximum,
            "training_sha256": info["training_sha256"],
            "source_messages_sha256": info["source_messages_sha256"],
            "source_training_sha256": info["source_training_sha256"],
            "decoded_sha256": sha(decoded_path),
            "all_supervised_tokens_unchanged": True,
            "all_supervised_positions_shift_only_by_schema_length": True,
            "all_non_card_text_unchanged": True,
            "all_schema_and_dropout_checks_pass": True,
        }
        dump(out / "verification-progress.json", summary)
        print(json.dumps({"pool": pool, "rows_verified": len(seen)}), flush=True)
    summary.update(
        status="PASS", rows=sum(p["rows"] for p in summary["pools"].values())
    )
    dump(out / "verification.json", summary)
    dump(out / "audit-selection.json", audit)
    print(
        json.dumps(
            {"status": "PASS", "rows": summary["rows"], "audit_rows": len(audit)}
        )
    )


if __name__ == "__main__":
    main()
