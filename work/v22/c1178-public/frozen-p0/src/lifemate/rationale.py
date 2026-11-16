"""Separate a rationale target from executable native tool-call text."""


def separate_rationale(text):
    text = text.strip()
    if not text.startswith("<think>"):
        return text, ""
    end = text.find("</think>")
    if end < 0:
        raise ValueError("Incomplete rationale is not an executable response")
    end += len("</think>")
    return text[end:].lstrip(), text[:end]
