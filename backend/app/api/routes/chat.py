import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.schemas import ChatRequest, FeedbackRequest
from app.deps import Container, current_persona, current_visitor, get_container
from app.permissions.personas import Persona

router = APIRouter(tags=["chat"])


@router.post("/chat/stream")
def chat_stream(req: ChatRequest, persona: Persona = Depends(current_persona),
                visitor: str = Depends(current_visitor), c: Container = Depends(get_container)):
    def sse():
        try:
            for ev in c.chat.stream(req.question.strip(), persona, req.conversation_id, visitor):
                yield f"event: {ev.type}\ndata: {json.dumps(ev.data)}\n\n"
        except Exception as e:  # noqa: BLE001 - report to client instead of a broken stream
            import logging

            logging.getLogger(__name__).exception("chat stream failed")
            yield f"event: error\ndata: {json.dumps({'message': type(e).__name__ + ': ' + str(e)[:300]})}\n\n"

    return StreamingResponse(sse(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversations")
def conversations(persona: Persona = Depends(current_persona),
                  visitor: str = Depends(current_visitor), c: Container = Depends(get_container)):
    return c.repo.list_conversations(persona.id, visitor)


def _own(c: Container, persona: Persona, visitor: str, conv_id: str) -> dict:
    conv = c.repo.get_conversation(conv_id)
    if not conv or conv["persona"] != persona.id or conv.get("owner", "") != visitor:
        raise HTTPException(404, "Conversation not found")
    return conv


@router.get("/conversations/{conv_id}")
def conversation(conv_id: str, persona: Persona = Depends(current_persona),
                 visitor: str = Depends(current_visitor), c: Container = Depends(get_container)):
    conv = _own(c, persona, visitor, conv_id)
    return {**conv, "messages": c.repo.list_messages(conv_id)}


@router.delete("/conversations/{conv_id}", status_code=204)
def delete_conversation(conv_id: str, persona: Persona = Depends(current_persona),
                        visitor: str = Depends(current_visitor),
                        c: Container = Depends(get_container)):
    _own(c, persona, visitor, conv_id)
    c.repo.delete_conversation(conv_id)


@router.post("/feedback", status_code=201)
def feedback(req: FeedbackRequest, c: Container = Depends(get_container)):
    c.repo.add_feedback(req.message_id, req.rating, req.comment)
    return {"ok": True}
