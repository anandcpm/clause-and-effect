"""Governance: say why each source was allowed, where it came from, and keep an audit trail.

* access_reason() - the policy rule that let this persona read a document
* lineage()       - owner, source system, date and lifecycle for a cited document
* audit_record()  - metadata-only record of one AI request (documents used, what access control
                    withheld, what guardrails did). Never the question or answer text.
"""
from __future__ import annotations

from app.permissions.personas import Persona

POLICY_VERSION = "access-policy v2 (simulated, client ethical walls)"


def access_reason(persona: Persona, meta: dict) -> str:
    sensitivity = meta.get("sensitivity", "department")
    dept = meta.get("department")
    if sensitivity == "privileged":
        return f"Client matter: you represent {meta.get('client')}"
    if sensitivity == "company":
        return "Company-wide: every employee"
    if sensitivity == "confidential":
        return "Confidential: executive clearance"
    if dept in persona.departments:
        return f"Department: {dept} is one of your teams"
    return "Executive: all departments"


def lineage(doc: dict | None, docs: dict[str, dict]) -> dict:
    doc = doc or {}
    sup = doc.get("superseded_by")
    return {
        "author": doc.get("author"), "doc_date": doc.get("doc_date"),
        "lifecycle": doc.get("lifecycle") or "current",
        "superseded_by": docs.get(sup, {}).get("title") if sup else None,
    }


def audit_record(*, persona: Persona, kind: str, config: dict, sources: list[dict],
                 withheld: int, checks: list[dict], outcome: str) -> dict:
    docs: dict[str, dict] = {}
    for s in sources:  # one entry per document, cited if any of its passages was cited
        d = docs.setdefault(s["document_id"], {"id": s["document_id"], "title": s["title"],
                                               "sensitivity": s.get("sensitivity"),
                                               "cited": False})
        d["cited"] = d["cited"] or bool(s.get("cited"))
    return {
        "persona": persona.id, "kind": kind, "config": {**config, "policy": POLICY_VERSION},
        "documents": list(docs.values()),
        "withheld": withheld,
        "guardrails": [{"name": c["name"], "stage": c["stage"], "action": c["action"],
                        "enforced": c["enforced"]} for c in checks if c["triggered"]],
        "outcome": outcome,
    }
