from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import uuid

router = APIRouter(prefix="/api/execute", tags=["execute"])

pending_confirmations: dict[str, dict] = {}


class ConfirmRequest(BaseModel):
    confirmation_id: str
    approved: bool
    session_id: str | None = None


@router.post("/confirm")
async def confirm_execution(request: ConfirmRequest):
    """Confirm or reject pending code execution."""
    
    if request.confirmation_id not in pending_confirmations:
        raise HTTPException(
            status_code=404,
            detail="Confirmation ID not found"
        )
    
    pending = pending_confirmations[request.confirmation_id]
    pending["approved"] = request.approved
    
    del pending_confirmations[request.confirmation_id]
    
    return {
        "status": "confirmed" if request.approved else "rejected",
        "confirmation_id": request.confirmation_id
    }


@router.get("/pending/{session_id}")
async def get_pending_confirmation(session_id: str):
    """Get pending confirmation for a session."""
    
    for conf_id, conf in pending_confirmations.items():
        if conf.get("session_id") == session_id:
            return {
                "confirmation_id": conf_id,
                **conf
            }
    
    return {"status": "none"}
