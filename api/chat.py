import json
from typing import AsyncGenerator
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from graph.state import AgentState
from graph.agent_graph import agent_graph

router = APIRouter(prefix="/api/chat", tags=["chat"])


async def generate_stream(message: str, session_id: str | None = None):
    """Generate SSE stream for chat response."""
    
    state = AgentState(
        messages=[HumanMessage(content=message)],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    yield f"event: thinking\ndata: {json.dumps({'content': 'Processing...'})}\n\n"
    
    try:
        result = agent_graph.invoke(state)
        
        messages = result["messages"]
        final_message = messages[-1]
        
        yield f"event: final\ndata: {json.dumps({'content': final_message.content})}\n\n"
        
    except Exception as e:
        yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"


@router.post("/stream")
async def chat_stream(
    payload: dict,
):
    """Stream chat response using SSE."""
    message = payload.get("message", "")
    session_id = payload.get("session_id")
    
    return StreamingResponse(
        generate_stream(message, session_id),
        media_type="text/event-stream"
    )
