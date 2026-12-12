from pathlib import Path

from fastapi import (APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile)

from app.deps import Container, current_persona, get_container
from app.ingestion.extractors import SUPPORTED, UnsupportedFileType
from app.permissions.personas import Persona
from app.permissions.policy import can_access, counts_as_withheld

router = APIRouter(prefix="/documents", tags=["documents"])
STORY_TYPES = {"Customer Success Story", "Case Study", "Sales Win Summary"}


def _visible(c: Container, persona: Persona) -> list[dict]:
    return [d for d in c.repo.list_documents() if can_access(persona, d)]


def _writable(c: Container) -> None:
    if not c.settings.allow_document_changes:
        raise HTTPException(403, "This shared demo is read-only: documents cannot be uploaded, "
                                 "deleted or re-indexed here.")


def _get_or_404(c: Container, persona: Persona, doc_id: str) -> dict:
    doc = c.repo.get_document(doc_id)
    # Another client's matter file gets the same 404 as a missing one: its existence is
    # privileged too. Other restricted documents say why access was refused.
    if not doc or (not can_access(persona, doc) and not counts_as_withheld(persona, doc)):
        raise HTTPException(404, "Document not found")
    if not can_access(persona, doc):
        raise HTTPException(403, f"{persona.title} does not have access to this document "
                                 "(simulated access control)")
    return doc


@router.get("")
def list_documents(department: str | None = None, doc_type: str | None = None,
                   persona: Persona = Depends(current_persona),
                   c: Container = Depends(get_container)):
    docs = _visible(c, persona)
    if department:
        docs = [d for d in docs if d["department"] == department]
    if doc_type:
        docs = [d for d in docs if d["doc_type"] == doc_type]
    hidden = sum(counts_as_withheld(persona, d) for d in c.repo.list_documents())
    return {"documents": docs, "hidden_count": hidden}


@router.get("/recent")
def recent(persona: Persona = Depends(current_persona), c: Container = Depends(get_container)):
    visible = {d["id"]: d for d in _visible(c, persona)}
    ids = [i for i in c.repo.recent_views(persona.id) if i in visible]
    if len(ids) < 6:  # pad with most recently indexed
        rest = sorted(visible.values(), key=lambda d: (d.get("doc_date") or ""), reverse=True)
        ids += [d["id"] for d in rest if d["id"] not in ids][: 6 - len(ids)]
    return [visible[i] for i in ids[:6]]


@router.get("/stories")
def stories(persona: Persona = Depends(current_persona), c: Container = Depends(get_container)):
    return [d for d in _visible(c, persona) if d["doc_type"] in STORY_TYPES]


@router.get("/{doc_id}")
def get_document(doc_id: str, persona: Persona = Depends(current_persona),
                 c: Container = Depends(get_container)):
    doc = _get_or_404(c, persona, doc_id)
    c.repo.record_view(doc_id, persona.id)
    return doc


@router.post("", status_code=202)
async def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    department: str = Form(...),
    doc_type: str = Form("Document"),
    sensitivity: str = Form("department"),
    title: str | None = Form(None),
    persona: Persona = Depends(current_persona),
    c: Container = Depends(get_container),
):
    _writable(c)
    name = Path(file.filename or "upload.txt").name
    data = await file.read()
    if len(data) > c.settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {c.settings.max_upload_mb} MB")
    try:
        doc = c.pipeline.register(name, data, overrides={
            "department": department, "doc_type": doc_type, "sensitivity": sensitivity,
            "title": title, "source": "Local Upload"})
    except UnsupportedFileType as e:
        raise HTTPException(415, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    (c.settings.uploads_dir / f"{doc['id']}_{name}").write_bytes(data)
    background.add_task(c.pipeline.index, doc["id"])
    doc.pop("content", None)
    return doc


@router.post("/{doc_id}/reindex", status_code=202)
def reindex(doc_id: str, background: BackgroundTasks,
            persona: Persona = Depends(current_persona), c: Container = Depends(get_container)):
    _writable(c)
    _get_or_404(c, persona, doc_id)
    c.repo.update_document(doc_id, status="pending")
    background.add_task(c.pipeline.index, doc_id)
    return {"id": doc_id, "status": "pending"}


@router.delete("/{doc_id}", status_code=204)
def delete(doc_id: str, persona: Persona = Depends(current_persona),
           c: Container = Depends(get_container)):
    _writable(c)
    _get_or_404(c, persona, doc_id)
    c.pipeline.delete(doc_id)
    for f in c.settings.uploads_dir.glob(f"{doc_id}_*"):
        f.unlink(missing_ok=True)


@router.get("/-/supported-types")
def supported_types():
    return sorted(SUPPORTED)
