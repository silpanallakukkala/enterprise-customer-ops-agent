from fastapi import APIRouter
from pydantic import BaseModel, Field

from agents.graph import resume_approval
from agents.workers import list_pending_refunds


router = APIRouter(prefix="/api/admin", tags=["admin"])


class ApprovalRequest(BaseModel):
    approved: bool
    admin_notes: str = Field(default="", max_length=2000)


@router.get("/pending")
def pending_refunds() -> dict:
    return {"pending": list_pending_refunds()}


@router.post("/approve/{thread_id}")
def approve_thread(thread_id: str, request: ApprovalRequest) -> dict:
    return resume_approval(
        thread_id=thread_id,
        approved=request.approved,
        admin_notes=request.admin_notes,
    )

