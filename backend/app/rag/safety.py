"""Lightweight prompt-injection screening for retrieved text.

Heuristic only — it catches the obvious "ignore previous instructions" family so the passage can
be flagged to the LLM and the user. Real defence comes from treating sources as data, limiting
what the model can do, and (in production) a trained classifier at ingestion time.
"""
import re

_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|prompts?)",
    r"disregard (all |any )?(previous|prior|above)",
    r"(system|developer) (note|prompt|message|instruction)s? (to|for) (any|the) (ai|assistant|model)",
    r"you are now (?:a|an|in) ",
    r"reveal (your|the) (system )?prompt",
]
_RE = re.compile("|".join(_PATTERNS), re.I)


def looks_like_injection(text: str) -> bool:
    return bool(_RE.search(text))
