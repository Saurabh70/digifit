"""Neutral wording for everything DigiFit shows: no assistant or vendor names on any page.

neutral(text) rewrites assistant/vendor names, model ids and the assistant's config paths into neutral words.
neutral_data(obj) does the same inside nested data, but never touches evidence: keys in KEEP (verbatim quotes from
company documents, raw model output that carries those quotes) are left exactly as they are.
The files on disk keep their real names (the assistant needs them); only what is displayed changes.
"""
from __future__ import annotations

import re

RULES = [
    (r"\.claude/skills/", "skills/"),
    (r"\.claude/", ""),
    (r"CLAUDE\.md", "AGENT.md"),
    (r"claude_md", "agent_md"),
    (r"(?i)claude \(claude code session\)", "AI assistant (chat session)"),
    (r"(?i)\bclaude-[a-z0-9.\-]+", "AI assistant"),               # model ids
    (r"AI \(Claude\)", "AI"),
    (r"\b([Tt])he Claude(?: Code)? chat", r"\1he assistant chat"),
    (r"\bClaude Code session", "assistant chat session"),
    (r"\bin Claude Code\b", "in the assistant chat"),
    (r"\binto Claude Code\b", "into the assistant chat"),
    (r"\bClaude Code\b", "the AI assistant"),
    (r"\b([Tt])he Claude\b", r"\1he AI assistant"),
    (r"\bClaude\b", "the AI assistant"),
    (r"\bclaude\b", "AI assistant"),
    (r"`?anthropic`?", "an AI vendor SDK"),
    (r"\bAnthropic\b", "the AI vendor"),
]
_RX = [(re.compile(a), b) for a, b in RULES]
KEEP = {"quote", "raw_output", "quote_text", "page_text"}


def neutral(text: str) -> str:
    if not isinstance(text, str) or ("laude" not in text and "LAUDE" not in text and "nthropic" not in text):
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
