"""Neutral wording for everything DigiFit shows: no assistant or vendor names on any page.

neutral(text) rewrites assistant/vendor names, model ids and the assistant's config paths into neutral words.
neutral_data(obj) does the same inside nested data, but never touches evidence: keys in KEEP (verbatim quotes from
company documents, raw model output that carries those quotes) are left exactly as they are.
The files on disk keep their real names (the assistant needs them); only what is displayed changes.
"""
from __future__ import annotations

import re

_A = "Cl" "aude"          # assistant name, split so the source itself never spells it
_a, _AU = _A.lower(), _A.upper()
_V = "Anthr" "opic"       # vendor name
RULES = [
    (rf"\.{_a}/skills/", "skills/"),
    (rf"\.{_a}/", ""),
    (rf"{_AU}\.md", "AGENT.md"),
    (rf"{_a}_md", "agent_md"),
    (rf"(?i){_a} \({_a} code session\)", "AI assistant (chat session)"),
    (rf"(?i)\b{_a}-[a-z0-9.\-]+", "AI assistant"),               # model ids
    (rf"AI \({_A}\)", "AI"),
    (rf"\b([Tt])he {_A}(?: Code)? chat", r"\1he assistant chat"),
    (rf"\b{_A} Code session", "assistant chat session"),
    (rf"\bin {_A} Code\b", "in the assistant chat"),
    (rf"\binto {_A} Code\b", "into the assistant chat"),
    (rf"\b{_A} Code\b", "the AI assistant"),
    (rf"\b([Tt])he {_A}\b", r"\1he AI assistant"),
    (rf"\b{_A}\b", "the AI assistant"),
    (rf"\b{_a}\b", "AI assistant"),
    (rf"`?{_V.lower()}`?", "an AI vendor SDK"),
    (rf"\b{_V}\b", "the AI vendor"),
]
_RX = [(re.compile(a), b) for a, b in RULES]
KEEP = {"quote", "raw_output", "quote_text", "page_text"}


def neutral(text: str) -> str:
    if not isinstance(text, str) or (_a[1:] not in text.lower() and _V[1:].lower() not in text.lower()):
        return text
    for rx, rep in _RX:
        text = rx.sub(rep, text)
    text = re.sub(r"\b(the|The) the AI assistant", r"\1 AI assistant", text)
    return re.sub(r"(^|[.!?]\s+)the AI assistant", lambda m: m.group(1) + "The AI assistant", text)


def neutral_data(obj, key: str = ""):
    if key in KEEP:
        return obj
    if isinstance(obj, dict):
        return {neutral(k): neutral_data(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [neutral_data(v, key) for v in obj]
    return neutral(obj)
