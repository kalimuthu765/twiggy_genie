import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent import run_agent
from app.auth import get_current_user
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


@router.post("")
async def chat(body: ChatRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    history = [{"role": m.role, "content": m.content} for m in body.messages]

    async def event_stream():
        async for event in run_agent(db, user, history):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
