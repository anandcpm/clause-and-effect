from fastapi import APIRouter, Depends, Query

from app.observability.metrics import overview
from app.deps import Container, current_persona, get_container
from app.permissions.personas import DEPARTMENTS, PERSONAS, SENSITIVITIES, Persona
from app.permissions.policy import can_access

router = APIRouter(tags=["system"])

DOC_TYPES = [
    "Customer Success Story", "Case Study", "Sales Win Summary", "Competitive Battlecard",
    "Product Requirements", "Product Documentation", "Internal Policy", "Meeting Notes",
    "Architecture Document", "FAQ", "Onboarding Guide", "Playbook", "Report",
    "Agreement", "Correspondence", "Legal Memorandum", "Evidence", "Case Timeline",
]

SUGGESTIONS = {
    "sales_rep": [
        "How do we position against FileFast in a competitive deal?",
        "What discount can I approve without VP sign-off?",
        "Summarize the Orbitkite Drones win and why we won.",
        "What is our Q3 2026 revenue?",
    ],
    "csm": [
        "What are the steps to onboard a new BetterCallAI Counsel customer?",
        "Why is Tidewater Logistics at risk of churning?",
        "What is our refund policy for formation orders?",
        "What were the top support ticket drivers last quarter?",
    ],
    "eng_manager": [
        "What caused the state filing API outage in August?",
        "Describe the architecture of the BetterCallAI platform.",
        "What are the on-call escalation steps for a Sev-1?",
        "What are the requirements for Compliance Autopilot?",
    ],
    "executive": [
        "What is our Q3 2026 revenue and how does it compare to plan?",
        "Which customer stories best show ROI for small businesses?",
        "What are the biggest risks discussed at the last board meeting?",
        "How does the 2027 merit cycle budget work?",
    ],
    "counsel_acme": [
        "Summarize the ACME contract dispute with Kestrel.",
        "Review the commercial contract dispute and recommend the strongest legal strategy to win the case.",
        "What remedies does the Master Services Agreement give ACME?",
        "What are the biggest risks in ACME's position?",
        "What are the recommended next steps and deadlines?",
    ],
}

PLANNED_CONNECTORS = [
    ("Google Drive", "Docs, Sheets and PDFs with folder-level ACLs"),
    ("Slack", "Channel history and threads from public channels"),
    ("Jira", "Issues, epics and comments"),
    ("Confluence", "Spaces and pages with page restrictions"),
    ("GitHub", "READMEs, ADRs and pull-request discussions"),
    ("Salesforce", "Accounts, opportunities and notes"),
    ("Gong", "Call transcripts and deal insights"),
]


@router.get("/health")
def health(c: Container = Depends(get_container)):
    docs = c.repo.list_documents()
    return {
        "status": "ok",
        "llm_provider": c.llm.name, "llm_model": c.llm.model,
        "embedding_provider": c.embeddings.name, "embedding_model": c.embeddings.model,
        "offline_mode": c.llm.name == "mock",
        "documents": len(docs), "chunks": c.store.count(),
        "top_k": c.settings.top_k,
        "similarity_threshold": c.settings.similarity_threshold
        if c.settings.similarity_threshold is not None else c.embeddings.default_threshold,
        "chunk_size": c.settings.chunk_size, "chunk_overlap": c.settings.chunk_overlap,
        "document_changes": c.settings.allow_document_changes,
        "environment": c.settings.environment,
        "budget_exhausted": getattr(c.llm, "primary", None) is not None and c.llm.name == "mock",
    }


@router.get("/personas")
def personas():
    return [
        {"id": p.id, "name": p.name, "title": p.title, "avatar": p.avatar,
         "departments": list(p.departments), "can_view_confidential": p.can_view_confidential,
         "description": p.description, "client": p.client}
        for p in PERSONAS.values()
    ]


@router.get("/meta")
def meta():
    # Privileged matter files come from the client's matter workspace, not from uploads.
    return {"departments": DEPARTMENTS, "doc_types": DOC_TYPES,
            "sensitivities": [s for s in SENSITIVITIES if s != "privileged"]}


@router.get("/suggestions")
def suggestions(persona: Persona = Depends(current_persona)):
    return SUGGESTIONS.get(persona.id, SUGGESTIONS["executive"])


@router.get("/sources")
def sources(persona: Persona = Depends(current_persona), c: Container = Depends(get_container)):
    counts: dict[str, int] = {}
    for d in c.repo.list_documents():
        if can_access(persona, d):
            counts[d["source"]] = counts.get(d["source"], 0) + 1
    active = [{"name": k, "documents": v, "status": "connected",
               "simulated": k != "Local Upload"} for k, v in sorted(counts.items())]
    planned = [{"name": n, "description": desc, "status": "planned"}
               for n, desc in PLANNED_CONNECTORS]
    return {"active": active, "planned": planned}


@router.get("/metrics/overview")
def metrics_overview(days: int = Query(7, ge=1, le=90), c: Container = Depends(get_container)):
    return overview(c.repo, days)


@router.get("/audit")
def audit(limit: int = Query(50, ge=1, le=200), persona: Persona = Depends(current_persona),
          c: Container = Depends(get_container)):
    """Governance audit trail (metadata only). Executives see every persona's records,
    everyone else only their own: a simulated stand-in for an auditor role."""
    scope = None if persona.can_view_confidential else persona.id
    return {"scope": "all" if scope is None else "own", "records": c.repo.list_audit(limit, scope)}


@router.get("/metrics/summary")
def metrics(c: Container = Depends(get_container)):
    return c.repo.metrics_summary()
