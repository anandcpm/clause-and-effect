"""SIMULATED enterprise access control — demo personas, not real authentication.

Each document carries a `department` and a `sensitivity`:
  company      -> every employee can read it
  department   -> only personas whose role covers that department
  confidential -> executives only

In production these would come from an identity provider (Okta/Entra ID group claims via
SSO) and from source-system ACLs synced by connectors.
"""
from __future__ import annotations

from dataclasses import dataclass

DEPARTMENTS = [
    "Sales", "Customer Success", "Legal", "Product Management", "Engineering",
    "Human Resources", "Finance", "Customer Support",
]
SENSITIVITIES = ["company", "department", "confidential"]


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    title: str
    avatar: str
    departments: tuple[str, ...]
    can_view_confidential: bool = False
    description: str = ""


PERSONAS: dict[str, Persona] = {
    p.id: p
    for p in [
        Persona("sales_rep", "Jordan Blake", "Sales Representative", "JB",
                ("Sales", "Customer Success", "Product Management"),
                description="Sees sales, customer success and product material."),
        Persona("csm", "Marcus Chen", "Customer Success Manager", "MC",
                ("Customer Success", "Customer Support", "Sales", "Product Management"),
                description="Sees customer-facing teams' material and product docs."),
        Persona("eng_manager", "Rosa Delgado", "Engineering Manager", "RD",
                ("Engineering", "Product Management", "Customer Support"),
                description="Sees engineering, product and support material."),
        Persona("executive", "Maya Okafor", "Executive (CEO)", "MO",
                tuple(DEPARTMENTS), can_view_confidential=True,
                description="Sees everything, including confidential finance, HR and board material."),
    ]
}
DEFAULT_PERSONA = "executive"


def get_persona(persona_id: str | None) -> Persona:
    return PERSONAS.get(persona_id or DEFAULT_PERSONA, PERSONAS[DEFAULT_PERSONA])
