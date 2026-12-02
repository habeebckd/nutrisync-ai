from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import Field

from app.ai.assistant import ChatResult, chat
from app.ai.providers import LLMProvider, get_provider
from app.api.deps import CurrentUser, DbSession
from app.core.rate_limit import rate_limit
from app.schemas.common import Schema

router = APIRouter(prefix="/assistant", tags=["assistant"], dependencies=[Depends(rate_limit("assistant"))])


class ChatIn(Schema):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None


@router.post("/chat", response_model=ChatResult)
def assistant_chat(
    body: ChatIn, user: CurrentUser, db: DbSession, provider: Annotated[LLMProvider, Depends(get_provider)]
) -> ChatResult:
    """Proposed actions are never executed here; the client confirms them via normal endpoints."""
    return chat(db, user, provider, body.message, body.conversation_id)
