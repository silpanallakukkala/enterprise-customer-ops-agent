from fastapi import APIRouter
from pydantic import BaseModel, Field

from agents.graph import run_chat_turn


router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    thread_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=5000)


@router.post("/chat")
def chat(request: ChatRequest) -> dict:
    return run_chat_turn(
        user_id=request.user_id,
        thread_id=request.thread_id,
        message=request.message,
    )

