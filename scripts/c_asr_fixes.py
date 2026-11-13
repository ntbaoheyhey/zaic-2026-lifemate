"""Optional speech-to-text fixes; off by default and no model/controller mutation."""

from __future__ import annotations

import re

from c_asr_common import normalized_text, words

ENTITY_FIELDS = frozenset(
    {
        "name",
        "title",
        "label",
        "room",
        "location",
        "city",
        "address",
        "home_address",
        "work_address",
        "brand",
        "artist",
        "playlist",
        "destination",
        "origin",
    }
)


def named_values(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ENTITY_FIELDS and isinstance(value, str):
                yield value
            elif isinstance(value, (dict, list)):
                yield from named_values(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from named_values(value)


def capitals(text):
    run = []
    for token in words(text) + [""]:
        if token[:1].isupper():
            run.append(token)
        else:
            if 2 <= len(run) <= 6:
                yield " ".join(run)
            run = []


def visible_context(sample, clip, recognized, catalog):
    """Only known fields from this sample and preceding turns; labels never read."""
    if clip not in [sample["audio"]] + [
        h.get("audio") for h in sample.get("history", []) if h.get("role") == "user"
    ]:
        raise ValueError("Clip outside this sample")
    entities = list(named_values(sample.get("context", {}).get("user_profile", {})))
    previous = []
    for turn in sample.get("history", []):
        if turn.get("role") == "user":
            if turn.get("audio") == clip:
                break
            text = recognized.get(turn.get("audio"), "")
            if text:
                previous.append(text)
                entities.extend(capitals(text))
        elif turn.get("role") == "assistant":
            text = turn.get("text", "")
            if isinstance(text, str):
                previous.append(text)
                entities.extend(capitals(text))
            entities.extend(named_values(turn.get("tool_results", [])))
    # Only installed tools and app metadata, never hidden initial app state.
    installed = sample.get("context", {}).get("installed_apps", {})
    spec_phrases = []
    for app in catalog.get("apps", []):
        aid = app["id"]
        if aid not in installed:
            continue
        spec_phrases.append(app.get("name_vi", ""))
        allowed = set(installed[aid].get("tools", []))
        for tool in app.get("tools", []):
            if tool["name"] not in allowed:
                continue
            spec_phrases.extend([tool["name"], tool.get("description", "")])

            def enums(node):
                if isinstance(node, dict):
                    for value in node.get("enum", []):
                        if isinstance(value, str):
                            yield value
                    for key, value in node.items():
                        if key != "enum":
                            yield from enums(value)
                elif isinstance(node, list):
                    for value in node:
                        yield from enums(value)

            entities.extend(enums(tool.get("parameters", {})))
    unique = {}
    for entity in entities:
        canonical = normalized_text(entity)
        if (
            2 <= len(canonical.split()) <= 6
            and len(canonical) <= 72
            and not any(c.isdigit() for c in canonical)
        ):
            unique.setdefault(canonical, entity)
    return {
        "entities": list(unique.values())[:256],
        "previous_text": previous,
        "spec_phrases": [s for s in spec_phrases if s],
    }


def limited_distance(a, b, limit=2):
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        row = [limit + 1] * (len(b) + 1)
        row[0] = i
        for j in range(max(1, i - limit), min(len(b), i + limit) + 1):
            row[j] = min(
                previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (left != b[j - 1])
            )
        if min(row) > limit:
            return limit + 1
        previous = row
    return min(previous[-1], limit + 1)


def runtime_snap(text, context, *, enabled=False):
    """Replace a unique near-match to a visible multiword entity; numbers untouched."""
    if not enabled:
        return text, []
    matches = list(re.finditer(r"\w+", text))
    tokens = [m.group() for m in matches]
    candidates = [
        (candidate, normalized_text(candidate)) for candidate in context["entities"]
    ]
    proposals = []
    for start in range(len(tokens)):
        for width in range(2, 7):
            if start + width > len(tokens):
                break
            phrase = " ".join(tokens[start : start + width])
            norm = normalized_text(phrase)
            if any(c.isdigit() for c in phrase):
                continue
            if any(
                not re.fullmatch(
                    r"[\s-]+", text[matches[i].end() : matches[i + 1].start()]
                )
                for i in range(start, start + width - 1)
            ):
                continue
            choices = []
            exact = False
            for candidate, target in candidates:
                if target == norm:
                    exact = True
                    break
                # Fixed precision-oriented rule, specified before any dev result.
                if (
                    abs(len(target) - len(norm)) > 2
                    or abs(len(target.split()) - width) > 1
                ):
                    continue
                d = limited_distance(target, norm)
                ratio = d / max(1, len(target), len(norm))
                if 0 < d <= 2 and ratio <= 0.20:
                    choices.append((ratio, d, candidate))
            if exact or not choices:
                continue
            choices.sort()
            best = choices[0]
            if len(choices) > 1 and choices[1][:2] == best[:2]:
                continue
            proposals.append((best[0], best[1], start, start + width, best[2]))
    chosen = []
    occupied = set()
    for ratio, d, start, end, replacement in sorted(proposals):
        positions = set(range(start, end))
        if positions & occupied:
            continue
        chosen.append(
            {
                "start": matches[start].start(),
                "end": matches[end - 1].end(),
                "before": text[matches[start].start() : matches[end - 1].end()],
                "after": replacement,
                "distance": d,
                "ratio": ratio,
            }
        )
        occupied |= positions
        if len(chosen) == 2:
            break
    updated = text
    for edit in sorted(chosen, key=lambda x: x["start"], reverse=True):
        updated = updated[: edit["start"]] + edit["after"] + updated[edit["end"] :]
    return updated, sorted(chosen, key=lambda x: x["start"])


def context_prompt(context, *, enabled=False):
    """Runtime-only Whisper prefix; token limit is enforced by its processor."""
    if not enabled:
        return ""
    phrases = list(context["entities"])
    phrases.extend(context["previous_text"][-2:])
    # Rare domain terms are not guessed: they must be in installed runtime specs.
    seen = set(normalized_text(" ".join(phrases)).split())
    terms = []
    for phrase in context["spec_phrases"]:
        for word in words(phrase):
            key = word.casefold()
            if len(word) >= 4 and key not in seen:
                terms.append(word)
                seen.add(key)
    phrases.append(" ".join(terms[:80]))
    return "; ".join(phrases)[:1400]


def apply_fix(text, sample, clip, recognized, catalog, *, flag="off"):
    if flag == "off":
        return text, []
    if flag != "runtime_snap":
        raise ValueError("Unsupported text fix flag")
    return runtime_snap(
        text, visible_context(sample, clip, recognized, catalog), enabled=True
    )


def sanitize_sample(sample):
    """A GPU inference input, explicitly excluding current/history gold text and labels."""
    history = []
    for turn in sample.get("history", []):
        if turn.get("role") == "user":
            history.append({"role": "user", "audio": turn["audio"]})
        elif turn.get("role") == "assistant":
            history.append(
                {k: turn[k] for k in ["role", "text", "tool_results"] if k in turn}
            )
    ctx = sample.get("context", {})
    return {
        "id": sample["id"],
        "audio": sample["audio"],
        "history": history,
        "context": {
            k: ctx[k]
            for k in [
                "user_profile",
                "installed_apps",
                "current_time",
                "timezone",
                "location",
            ]
            if k in ctx
        },
    }


def merge_catalogs(catalogs):
    apps = {}
    for catalog in catalogs:
        for app in catalog["apps"]:
            if app["id"] not in apps:
                apps[app["id"]] = {k: v for k, v in app.items() if k != "tools"} | {
                    "tools": []
                }
            existing = {t["name"] for t in apps[app["id"]]["tools"]}
            apps[app["id"]]["tools"].extend(
                t for t in app.get("tools", []) if t["name"] not in existing
            )
    return {"apps": list(apps.values())}
