"""Sample train-observed syllable errors; report achieved CER, never invent edits."""

import argparse
import json
import random
import re
from pathlib import Path


def distance(a, b):
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(
                min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (ca != cb))
            )
        previous = current
    return previous[-1]


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def apply(text, confusions, target=None, seed=2026):
    rng = random.Random(seed)
    target = rng.uniform(0.05, 0.12) if target is None else target
    if not 0 <= target <= 1:
        raise ValueError("CER target must be between zero and one")
    spans = list(re.finditer(r"\w+", text))
    tokens = [m.group().casefold() for m in spans]
    candidates = []
    for pattern in confusions["patterns"]:
        before = pattern["from"].split()
        if not before:
            # Insertions carry a train-derived left context, never a sentence.
            context = pattern.get("left_context")
            for i, token in enumerate(tokens):
                if context and token == context:
                    candidates.append(
                        (
                            spans[i].end(),
                            spans[i].end(),
                            " " + pattern["to"],
                            pattern["weight"],
                        )
                    )
            continue
        for i in range(len(tokens) - len(before) + 1):
            if tokens[i : i + len(before)] == before:
                candidates.append(
                    (
                        spans[i].start(),
                        spans[i + len(before) - 1].end(),
                        pattern["to"],
                        pattern["weight"],
                    )
                )
    clean = normalize(text)
    best, best_cer, best_gap = text, 0.0, target
    # Bounded weighted search over only observed applicable patterns.
    for _ in range(64):
        edits, used = [], []
        pending = list(candidates)
        for _step in range(min(12, len(pending))):
            pick = rng.choices(pending, weights=[p[3] for p in pending], k=1)[0]
            pending.remove(pick)
            start, end, replacement, _weight = pick
            if any(start <= b and end >= a for a, b in used):
                continue
            edits.append((start, end, replacement))
            used.append((start, end))
            noisy = text
            for a, b, value in sorted(edits, reverse=True):
                noisy = noisy[:a] + value + noisy[b:]
            noisy = re.sub(r"\s+", " ", noisy).strip()
            cer = distance(clean, normalize(noisy)) / max(1, len(clean))
            gap = abs(cer - target)
            if gap < best_gap:
                best, best_cer, best_gap = noisy, cer, gap
            if cer >= target:
                break
    return {
        "audio_text": text,
        "audio_text_asr": best,
        "target_cer": target,
        "achieved_cer": best_cer,
        "changed": best != text,
        "applicable_patterns": len(candidates),
        "seed": seed,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text")
    p.add_argument("--target-cer", type=float)
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument(
        "--confusions",
        type=Path,
        default=Path(__file__).with_name("asr_confusions.json"),
    )
    args = p.parse_args()
    print(
        json.dumps(
            apply(
                args.text,
                json.loads(args.confusions.read_text()),
                args.target_cer,
                args.seed,
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
