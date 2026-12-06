"""Access policy, enforced in the backend before any text reaches the LLM.

Two layers (defence in depth):
1. `vector_filter()` pushes the rule into the ChromaDB query, so restricted chunks are never
   even retrieved.
2. `can_access()` re-checks every hit in Python, so a bug in a filter or a mis-tagged vector
   cannot leak content.
"""
from __future__ import annotations

from .personas import Persona


def can_access(persona: Persona, meta: dict) -> bool:
    sensitivity = meta.get("sensitivity", "department")
    if sensitivity == "company":
        return True
    if sensitivity == "confidential":
        return persona.can_view_confidential
    return meta.get("department") in persona.departments or persona.can_view_confidential


def vector_filter(persona: Persona) -> dict | None:
    if persona.can_view_confidential:
        return None  # executives see everything
    return {
        "$or": [
            {"sensitivity": "company"},
            {"$and": [
                {"sensitivity": "department"},
                {"department": {"$in": list(persona.departments)}},
            ]},
        ]
    }
