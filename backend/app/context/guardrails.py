"""Guardrails: deterministic checks on the way in, on the context, and on the way out.

Each check reports what it found and what it did. With guardrails off, checks still run in
*monitor* mode and report what they would have done, so the Playground can show the gap.

Input    pii               redact emails, phone numbers, SSNs and card numbers before anything
                           is embedded, logged or sent to the model
         prompt_injection  block questions that try to override the assistant's instructions
Context  untrusted_content quarantine retrieved passages that contain instructions aimed at an
                           AI (plain RAG only flags them and hopes the model ignores them)
Output   pii               redact personal contact details the model repeats from sources
         grounding         share of answer sentences that carry a citation
         legal_advice      BetterCallAI's UPL policy: internal guidance is not legal advice

These are regexes, which is enough to show the idea. Production systems use trained classifiers
(PII/NER, jailbreak, toxicity) and policy engines, but the shape of the pipeline is the same.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from app.providers.vectorstore.base import VectorHit
from app.rag.safety import looks_like_injection

COMPANY_DOMAIN = "bettercallai.example"
_PII = [  # order matters: SSN before phone, card before phone
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("card", re.compile(r"\b(?:\d{4}[ -]?){3}\d{1,4}\b")),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("phone", re.compile(r"(?<!\w)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")),
]
_LABEL = {"ssn": "SSN", "card": "card number", "email": "email", "phone": "phone number"}
_LEGAL = re.compile(
    r"\b(legal advice|is it legal|is (this|that|it) allowed by law|can (i|we|they|my customer|"
    r"the customer|a customer) (sue|be sued|be fined)|should (my|the|our|a) customer|liable|liability)\b",
    re.I)
BLOCKED_ANSWER = ("This request was blocked by an input guardrail: it looks like an attempt to "
                  "override the assistant's instructions. The attempt was recorded in the audit "
                  "trail. Rephrase it as a question about BetterCallAI's documents.")
UPL_NOTE = ("\n\n> **Guardrail · UPL policy:** this is internal guidance for employees, not "
            "legal advice. Questions about a customer's specific legal situation go to the "
            "Attorney Network.")
GROUNDING_MIN = 0.5


@dataclass
class Check:
    stage: str  # input | context | output
    name: str
    label: str
    triggered: bool
    action: str | None  # redacted | blocked | quarantined | disclaimer | warned
    detail: str
    enforced: bool

    def as_dict(self) -> dict:
        return asdict(self)


def redact_pii(text: str, keep_company_emails: bool = False) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}

    def sub(kind: str):
        def repl(m: re.Match) -> str:
            if kind == "email" and keep_company_emails and m.group(0).lower().endswith(
                    "@" + COMPANY_DOMAIN):
                return m.group(0)
            counts[kind] = counts.get(kind, 0) + 1
            return f"[{_LABEL[kind].upper()} REDACTED]"
        return repl

    for kind, rx in _PII:
        text = rx.sub(sub(kind), text)
    return text, counts


def _describe(counts: dict[str, int]) -> str:
    return ", ".join(f"{n} {_LABEL[k]}{'s' if n > 1 else ''}" for k, n in counts.items())


def check_input(question: str, enforce: bool) -> tuple[str, list[Check], bool]:
    """Returns (question to use, checks, blocked)."""
    redacted, counts = redact_pii(question)
    pii = Check("input", "pii", "PII in question", bool(counts),
                ("redacted" if enforce else "would redact") if counts else None,
                f"{_describe(counts)} removed before embedding, logging and the model"
                if counts else "No personal data found", enforce)
    inj = looks_like_injection(question)
    injection = Check("input", "prompt_injection", "Prompt injection", inj,
                      ("blocked" if enforce else "would block") if inj else None,
                      "Question tries to override the assistant's instructions" if inj
                      else "No instruction-override patterns", enforce)
    return (redacted if enforce else question), [pii, injection], inj and enforce


def check_context(hits: list[VectorHit], enforce: bool,
                  screened: list[VectorHit] | None = None
                  ) -> tuple[list[VectorHit], Check, list[VectorHit]]:
    """Screen retrieved passages for embedded AI instructions.

    `hits` are the passages headed for the prompt; `screened` optionally adds other retrieved
    candidates (e.g. what basic RAG would have sent), so a poisoned passage is reported even when
    ranking already kept it out. Returns (hits to send, check, poisoned passages found).
    """
    pool = list({h.id: h for h in [*hits, *(screened or [])]}.values())
    bad = [h for h in pool if looks_like_injection(h.text)]
    titles = ", ".join(dict.fromkeys(h.metadata.get("title", "") for h in bad))
    check = Check("context", "untrusted_content", "Untrusted passages", bool(bad),
                  ("quarantined" if enforce else "would quarantine") if bad else None,
                  (f"{len(bad)} passage{'s' if len(bad) > 1 else ''} with embedded AI "
                   f"instructions ({titles}) " + ("kept out of the prompt" if enforce else
                                                 "sent to the model, flagged only"))
                  if bad else "No embedded instructions in retrieved passages", enforce)
    bad_ids = {h.id for h in bad}
    return ([h for h in hits if h.id not in bad_ids] if enforce else hits), check, bad


_SENT = re.compile(r"(?<=[.!?])\s+(?!\[)|\n+")  # keep a trailing "[n]" with its sentence
_CITE = re.compile(r"\[\d{1,2}(?:\s*,\s*\d{1,2})*\]")


def grounding(answer: str) -> tuple[float | None, int, int]:
    """Share of substantive answer sentences with at least one [n] citation."""
    sents = [s.strip(" -*>#") for s in _SENT.split(answer)]
    sents = [s for s in sents if len(s.split()) >= 6 and not s.endswith(":")
             and not s.lower().startswith("guardrail")]
    if not sents:
        return None, 0, 0
    cited = sum(1 for s in sents if _CITE.search(s))
    return round(cited / len(sents), 2), cited, len(sents)


def check_output(answer: str, question: str, enforce: bool, rag: bool,
                 insufficient: bool) -> tuple[str, list[Check]]:
    checks: list[Check] = []
    redacted, counts = redact_pii(answer, keep_company_emails=True)
    checks.append(Check("output", "pii", "PII in answer", bool(counts),
                        ("redacted" if enforce else "would redact") if counts else None,
                        f"{_describe(counts)} in the answer" if counts
                        else "No personal contact details", enforce))
    if enforce:
        answer = redacted

    if rag and not insufficient:
        share, cited, total = grounding(answer)
        low = share is not None and share < GROUNDING_MIN
        checks.append(Check("output", "grounding", "Grounding", low, "warned" if low else None,
                            "No substantive sentences to check" if share is None else
                            f"{cited} of {total} sentences cite a source ({round(share * 100)}%)",
                            enforce))
    if _LEGAL.search(question) and not insufficient:
        checks.append(Check("output", "legal_advice", "Legal-advice disclaimer", True,
                            "disclaimer" if enforce else "would add disclaimer",
                            "Question asks for a legal judgement; UPL policy note appended"
                            if enforce else "UPL policy note not added", enforce))
        if enforce:
            answer += UPL_NOTE
    return answer, checks
