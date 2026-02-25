from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict

router = APIRouter(prefix="/api/execute", tags=["execute"])

# In-memory storage for pending confirmations
pending_confirmations: Dict[str, dict] = {}


class ConfirmRequest(BaseModel):
    tool_call_id: str
    approved: bool
    session_id: str | None = None


class ConfirmResponse(BaseModel):
    status: str
    message: str


@router.post("/confirm", response_model=ConfirmResponse)
async def confirm_execution(request: ConfirmRequest):
    """
    Confirm or reject a pending code execution.
    
    This endpoint is called when user confirms/rejects code execution
    that was paused waiting for HITL confirmation.
    """
    tool_call_id = request.tool_call_id
    
    if tool_call_id not in pending_confirmations:
        raise HTTPException(
            status_code=404,
            detail=f"No pending confirmation found for tool_call_id: {tool_call_id}"
        )
    
    confirmation_data = pending_confirmations[tool_call_id]
    
    if request.approved:
        # Mark as approved
        confirmation_result = {
            "approved": True,
            "tool_call_id": tool_call_id,
            "type": confirmation_data["type"],
            "args": confirmation_data["args"]
        }
        
        # Clean up pending confirmation
        del pending_confirmations[tool_call_id]
        
        return ConfirmResponse(
            status="approved",
            message=f"Code execution approved for {confirmation_data['type']}"
        )
    else:
        # Mark as rejected
        confirmation_result = {
            "approved": False,
            "tool_call_id": tool_call_id
        }
        
        # Clean up pending confirmation
        del pending_confirmations[tool_call_id]
        
        return ConfirmResponse(
            status="rejected",
            message=f"Code execution rejected for {confirmation_data['type']}"
        )


@router.get("/pending")
async def list_pending_confirmations():
    """List all pending confirmations (for debugging)."""
    return {
        "pending_confirmations": {
            k: {
                "type": v["type"],
                "args": v["args"]
            }
            for k, v in pending_confirmations.items()
        }
    }
