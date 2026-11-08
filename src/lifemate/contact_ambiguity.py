"""Clarify indistinguishable contacts using only already-visible observations."""

from __future__ import annotations

import re
import unicodedata


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", str(value)).casefold().split())


def mentioned(value, text):
    value = normalized(value)
    return bool(value) and bool(
        re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", text)
    )


def clarify_ambiguous_contact(action, item, observations):
    """Replace a guessed phone/SMS recipient with an actual clarification call.

    Only a successful current-turn contacts.search can establish ambiguity.
    Distinct names, explicit recipient identifiers, unique relation/phone cues,
    or a previously used contact in supplied history leave the proposal alone.
    No labels, demonstrations, environment state or future results are read.
    """
    name, args = action.get("name"), action.get("arguments", {})
    if name not in {"phone.call", "sms.send"} or not isinstance(args, dict):
        return action, None
    selected = args.get("contact_id")
    if not isinstance(selected, str) or args.get("phone_number"):
        return action, None
    contacts = None
    for call, result in reversed(observations):
        if call.get("name") == "contacts.search":
            if not isinstance(result, dict) or result.get("ok") is not True:
                return action, None
            contacts = result.get("contacts")
            break
    if not isinstance(contacts, list):
        return action, None
    by_id = {
        c["id"]: c
        for c in contacts
        if isinstance(c, dict)
        and isinstance(c.get("id"), str)
        and isinstance(c.get("name"), str)
        and normalized(c["name"])
    }
    if selected not in by_id:
        return action, None
    same = [
        c
        for c in by_id.values()
        if normalized(c["name"]) == normalized(by_id[selected]["name"])
    ]
    if len(same) < 2:
        return action, None
    history = item.get("history", [])
    # A prior actual use can resolve an anaphoric request. Abstain conservatively.
    if any(
        call.get("arguments", {}).get("contact_id") == selected
        for turn in history
        if turn.get("role") == "assistant"
        for call in turn.get("tool_calls", [])
    ):
        return action, None
    text = normalized(
        " ".join(
            [
                item.get("request", ""),
                *(t.get("text", "") for t in history if t.get("role") == "user"),
            ]
        )
    )
    if any(mentioned(c["id"], text) for c in same):
        return action, None
    for key in ("relation", "phone"):
        values = [normalized(c.get(key, "")) for c in same]
        if any(v and values.count(v) == 1 and mentioned(v, text) for v in values):
            return action, None
    return (
        {
            "name": "sys.ask_missing_info",
            "arguments": {
                "tool_name": name,
                "params": ["contact_id"],
            },
        },
        {"reason": "multiple_visible_contacts_with_same_name", "candidates": len(same)},
    )
