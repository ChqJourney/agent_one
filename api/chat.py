import json
import asyncio
from typing import AsyncGenerator, Dict, Any
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langchain_core.messages.ai import AIMessageChunk
from langgraph.types import Command
from graph.state import AgentState
from graph.agent_graph import agent_graph
from api.execute import pending_confirmations
from utils.logger import get_logger

logger = get_logger("api.chat", debug_mode=True, add_file_handler=True)

router = APIRouter(prefix="/api/chat", tags=["chat"])


async def generate_stream(
    message: str, 
    session_id: str | None = None,
    confirmation_result: dict | None = None
) -> AsyncGenerator[str, None]:
    """
    Generate SSE stream for chat response using LangGraph interrupt mechanism.
    
    Uses stream_mode=["messages", "updates"] to properly handle HITL interrupts.
    When interrupt occurs, detects __interrupt__ in updates and sends confirmation_needed event.
    Resume uses Command(resume=...) to continue from interrupted point.
    """
    
    # Build config with checkpoint for resume capability
    from langchain_core.runnables.config import RunnableConfig
    
    config: RunnableConfig = {"configurable": {"thread_id": session_id or "default"}}
    
    # Handle HITL resume: if confirmation_result provided, use Command to resume
    if confirmation_result:
        # Resume from interrupt with user response
        resume_value = "approved" if confirmation_result.get("approved") else "rejected"
        
        try:
            async for metadata, mode, chunk in agent_graph.astream(
                Command(resume=resume_value),
                config=config,
                stream_mode=["messages", "updates"],
                subgraphs=True
            ):
                # Yield each event from process_stream_event
                for event in process_stream_event(mode, chunk):
                    yield event
            return
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"
            return
    
    # Normal flow - start with user message
    state = AgentState(
        messages=[HumanMessage(content=message)],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    # Send thinking event
    yield f"event: thinking\ndata: {json.dumps({'content': 'Processing...'})}\n\n"
    
    try:
        async for metadata, mode, chunk in agent_graph.astream(
            state,
            config=config,
            stream_mode=["messages", "updates"],
            subgraphs=True
        ):
            if mode == "messages":
                msg, meta = chunk
                if isinstance(msg, AIMessageChunk) and msg.content:
                    yield f"event: token\ndata: {json.dumps({'content': msg.content})}\n\n"
            
            elif mode == "updates":
                # Check for interrupts (HITL)
                if isinstance(chunk, dict) and "__interrupt__" in chunk:
                    interrupts = chunk.get("__interrupt__", [])
                    for interrupt_info in interrupts:
                        # Get pending confirmation from interrupt
                        pending = None
                        if hasattr(interrupt_info, 'value'):
                            pending = interrupt_info.value
                        elif isinstance(interrupt_info, dict):
                            pending = interrupt_info.get("value")
                        
                        if pending and isinstance(pending, dict):
                            tool_call_id = pending.get("tool_call_id", "unknown")
                            
                            # Store for confirmation API
                            pending_confirmations[tool_call_id] = pending
                            
                            # Send confirmation_needed event
                            event_data = {
                                'type': pending.get('type', 'unknown'),
                                'args': pending.get('args', {}),
                                'tool_call_id': tool_call_id
                            }
                            yield f"event: confirmation_needed\ndata: {json.dumps(event_data)}\n\n"
                            
                            # End stream - client must reconnect with confirmation_result
                            return
                
                # Handle node updates (tool_start, tool_end)
                if isinstance(chunk, dict):
                    for node_name, node_output in chunk.items():
                        if node_name == "tool":
                            # Tool execution completed
                            if isinstance(node_output, dict) and "messages" in node_output:
                                msgs = node_output["messages"]
                                if msgs and isinstance(msgs[-1], ToolMessage):
                                    tool_msg = msgs[-1]
                                    yield f"event: tool_end\ndata: {json.dumps({'tool': 'code_executor', 'output': tool_msg.content})}\n\n"
        
        # If we get here without interrupt, get final state
        yield f"event: final\ndata: {json.dumps({'content': 'Stream completed'})}\n\n"
        
    except Exception as e:
        yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"


def process_stream_event(mode: str, chunk: Any):
    """Process stream events and yield SSE formatted events."""
    if mode == "messages":
        msg, metadata = chunk
        if isinstance(msg, AIMessageChunk) and msg.content:
            yield f"event: token\ndata: {json.dumps({'content': msg.content})}\n\n"
    elif mode == "updates":
        if isinstance(chunk, dict):
            if "__interrupt__" in chunk:
                # Handle interrupt during resume
                pass  # Already handled in main flow
            else:
                for node_name, node_output in chunk.items():
                    if node_name == "tool":
                        if isinstance(node_output, dict) and "messages" in node_output:
                            msgs = node_output["messages"]
                            if msgs and isinstance(msgs[-1], ToolMessage):
                                tool_msg = msgs[-1]
                                yield f"event: tool_end\ndata: {json.dumps({'tool': 'code_executor', 'output': tool_msg.content})}\n\n"


@router.post("/stream")
async def chat_stream(payload: dict):
    """
    Stream chat response using SSE with astream_events.
    
    Supports HITL (Human-in-the-Loop) for code execution:
    - When code execution is required, returns 'confirmation_needed' event
    - Client must call POST /api/execute/confirm to approve/reject
    - Then reconnect to this endpoint with 'confirmation_result' to continue
    
    Request body:
        - message: str - User message
        - session_id: str (optional) - Session ID for tracking
        - confirmation_result: dict (optional) - Result from HITL confirmation
    
    Events:
        - thinking: Initial processing started
        - token: LLM token generated
        - tool_start: Tool execution started
        - tool_end: Tool execution completed
        - confirmation_needed: HITL approval required
        - final: Response complete
        - error: Error occurred
    """
    message = payload.get("message", "")
    session_id = payload.get("session_id")
    confirmation_result = payload.get("confirmation_result")
    logger.debug(f"message:{message}, session_id:{session_id}, confirmation_result:{confirmation_result}")
    return StreamingResponse(
        generate_stream(message, session_id, confirmation_result),
        media_type="text/event-stream"
    )


@router.post("/stream/multi")
async def chat_stream_multi(payload: dict):
    """
    Stream chat response for multi-turn conversation using SSE.
    
    Similar to /stream but accepts a messages array for conversation history.
    
    Request body:
        - messages: list - Array of messages with role and content
        - session_id: str (optional) - Session ID for tracking
        - confirmation_result: dict (optional) - Result from HITL confirmation
    
    Message format:
        - role: str - "user", "assistant", or "tool"
        - content: str - Message content
        - tool_call_id: str (optional) - For tool messages
    """
    messages = payload.get("messages", [])
    session_id = payload.get("session_id")
    confirmation_result = payload.get("confirmation_result")
    
    if not messages:
        raise HTTPException(status_code=400, detail="messages array is required")
    
    # Convert message dicts to LangChain message objects
    lc_messages = []
    for msg in messages:
        if not isinstance(msg, dict):
            raise HTTPException(status_code=400, detail=f"Invalid message format: {msg}")
        
        role = msg.get("role")
        content = msg.get("content", "")
        
        if role == "user":
            lc_messages.append(HumanMessage(content=content))
        elif role == "assistant":
            lc_messages.append(AIMessage(content=content))
        elif role == "tool":
            tool_call_id = msg.get("tool_call_id", "")
            lc_messages.append(ToolMessage(content=content, tool_call_id=tool_call_id))
        else:
            raise HTTPException(status_code=400, detail=f"Unknown message role: {role}")
    
    # Build state with messages
    state = AgentState(
        messages=lc_messages,
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=confirmation_result
    )
    
    # For multi-turn, we use the last user message as the trigger
    # The full conversation history is in state["messages"]
    last_message = lc_messages[-1] if lc_messages else HumanMessage(content="")
    
    return StreamingResponse(
        generate_stream(str(last_message.content) if hasattr(last_message, 'content') else str(last_message), session_id, confirmation_result),
        media_type="text/event-stream"
    )
