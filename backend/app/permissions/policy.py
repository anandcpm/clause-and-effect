"""Access policy, enforced in the backend before any text reaches the LLM.

Two layers (defence in depth):
1. `vector_filter()` pushes the rule into the ChromaDB query (and `search` does the same in
   SQL), so restricted chunks are never even retrieved.
2. `can_access()` re-checks every hit in Python, so a bug in a filter or a mis-tagged vector
   cannot leak content.

Client matters (`sensitivity: privileged`, tagged with a `client`) sit behind an ethical wall:
only the Legal Counsel assigned to that client can read them, and a client-scoped persona can
read nothing else. `counts_as_withheld()` keeps walled-off documents out of every "N withheld"
count too, so no one can infer that another client's matter files exist.
"""
from __future__ import annotations

from .personas import Persona

PRIVILEGED = "privileged"


def can_access(persona: Persona, meta: dict) -> bool:
    sensitivity = meta.get("sensitivity", "department")
    if sensitivity == PRIVILEGED:
        return bool(persona.client) and meta.get("client") == persona.client
    if persona.client:  # Legal Counsel: their client's matter files only
        return False
    if sensitivity == "company":
        return True
    if sensitivity == "confidential":
        return persona.can_view_confidential
    return meta.get("department") in persona.departments or persona.can_view_confidential


def counts_as_withheld(persona: Persona, meta: dict) -> bool:
    """Whether a restricted document may be *counted* in a withheld total. Another client's
    matter files are never counted: even their existence is privileged."""
    return not can_access(persona, meta) and meta.get("sensitivity") != PRIVILEGED


def vector_filter(persona: Persona) -> dict:
    if persona.client:
        return {"$and": [{"sensitivity": PRIVILEGED}, {"client": persona.client}]}
    if persona.can_view_confidential:  # executives: everything outside the ethical wall
        return {"sensitivity": {"$ne": PRIVILEGED}}
    return {
        "$or": [
            {"sensitivity": "company"},
            {"$and": [
                {"sensitivity": "department"},
                {"department": {"$in": list(persona.departments)}},
            ]},
        ]
    }


def access_sql(persona: Persona, alias: str = "d") -> tuple[str, list]:
    """The same rule as `vector_filter`, as a SQL condition on the documents table."""
    if persona.client:
        return f" AND {alias}.sensitivity = ? AND {alias}.client = ?", [PRIVILEGED, persona.client]
    if persona.can_view_confidential:
        return f" AND {alias}.sensitivity != ?", [PRIVILEGED]
    marks = ",".join("?" * len(persona.departments))
    return (f" AND ({alias}.sensitivity = 'company' OR ({alias}.sensitivity = 'department' "
            f"AND {alias}.department IN ({marks})))", list(persona.departments))
