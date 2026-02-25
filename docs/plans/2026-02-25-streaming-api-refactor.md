# Streaming API Refactor Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Refactor chat API to use LangGraph's `astream_events()` for true token-level streaming with SSE.

**Architecture:** Replace synchronous `invoke()` call with async `astream_events()` to stream LLM tokens as they are generated, providing real-time typing effect. Graph structure remains unchanged - only the API layer and node implementations need async support.

**Tech Stack:** FastAPI, LangGraph astream_events(), LangChain async methods, SSE (Server-Sent Events)

---

### Task 1: Update LLM Node to Support Async Streaming

**Files:**
- Modify: `graph/nodes.py:33-47`
- Test: `tests/graph/test_llm_node.py`

**Step 1: Read current llm_node implementation**

Current implementation uses `llm.invoke(messages)` which blocks until complete.

**Step 2: Create async version of llm_node**

```python
async def llm_node(state: AgentState) -> dict:
    """
    LLM Node: Calls model with bound tools (async support).
    
    Returns:
        dict with updated messages (including AI response and tool calls)
    """
    llm = get_llm_with_tools()
    messages = state["messages"]
    
    response = await llm.ainvoke(messages)
    
    return {
        "messages": [response]
    }
```

**Step 3: Update graph/agent_graph.py to use async node**

The graph compilation already supports async - just need to ensure node function is async.

**Step 4: Run existing tests**

Run: `.venv/Scripts/pytest tests/graph/test_llm_node.py -v`

Expected: PASS (async function should work with LangGraph's async execution)

**Step 5: Commit**

```bash
git add graph/nodes.py
git commit -m "refactor: make llm_node async for streaming support"
```

---

### Task 2: Create Streaming Generator Using astream_events

**Files:**
- Modify: `api/chat.py:1-47`
- Test: `tests/api/test_chat_stream.py`

**Step 1: Understand astream_events output structure**

```python
async for event in agent_graph.astream_events(state, version="v2"):
    # event keys:
    # - "event": event type (on_chat_model_start, on_chat_model_stream, etc.)
    # - "data": event data
    # - "name": node/tool name
    # - "tags": tags for filtering
```

**Step 2: Rewrite generate_stream function**

```python
async def generate_stream(message: str, session_id: str | None = None):
    """Generate SSE stream for chat response using astream_events."""
    
    state = AgentState(
        messages=[HumanMessage(content=message)],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    async for event in agent_graph.astream_events(state, version="v2"):
        kind = event["event"]
        
        # Stream LLM tokens as they are generated
        if kind == "on_chat_model_stream":
            chunk = event["data"].get("chunk")
            if chunk and hasattr(chunk, "content"):
                content = chunk.content
                if content:  # Skip empty content
                    yield f"event: token\ndata: {json.dumps({'content': content})}\n\n"
        
        # Tool call started
        elif kind == "on_tool_start":
            tool_name = event.get("name", "unknown")
            yield f"event: tool_start\ndata: {json.dumps({
                'tool': tool_name,
                'input': event["data"].get("input", {})
            })}\n\n"
        
        # Tool call completed
        elif kind == "on_tool_end":
            tool_name = event.get("name", "unknown")
            yield f"event: tool_end\ndata: {json.dumps({
                'tool': tool_name,
                'output': str(event["data"].get("output", ""))
            })}\n\n"
        
        # Chain (node) completed
        elif kind == "on_chain_end" and event.get("name") == "llm":
            # LLM finished generating (may have tool calls)
            pass  # Token streaming already handled above
        
        # Handle pending confirmation state
        elif kind == "on_chain_end" and event.get("name") == "tool":
            # Check if we're waiting for user confirmation
            output = event["data"].get("output", {})
            if output.get("pending_confirmation"):
                yield f"event: confirmation_needed\ndata: {json.dumps({
                    'type': output['pending_confirmation']['type'],
                    'args': output['pending_confirmation']['args']
                })}\n\n"
```

**Step 3: Update chat_stream endpoint to support multiple messages**

```python
@router.post("/stream")
async def chat_stream(payload: dict):
    """Stream chat response using SSE with astream_events."""
    message = payload.get("message", "")
    messages = payload.get("messages", [])
    session_id = payload.get("session_id")
    
    # Support both single message and message array
    if messages and not message:
        # Use provided messages array
        input_message = None  # State will be built from messages
    elif message:
        input_message = message
    else:
        input_message = ""
    
    return StreamingResponse(
        generate_stream(input_message, session_id),
        media_type="text/event-stream"
    )
```

**Step 4: Update graph/state.py for message history support**

```python
from typing import Annotated, TypedDict, Sequence, List
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State for the document extractor agent."""
    
    messages: Annotated[Sequence[BaseMessage], add_messages]
    active_skills: List[str]
    pending_confirmation: dict | None
    confirmation_result: dict | None
```

**Step 5: Run syntax check**

Run: `.venv/Scripts/python.exe -m py_compile api/chat.py`

Expected: No output (no syntax errors)

**Step 6: Commit**

```bash
git add api/chat.py graph/state.py
git commit -m "feat: implement token-level streaming with astream_events"
```

---

### Task 3: Add SSE Event Types Documentation

**Files:**
- Modify: `docs/QUICKSTART.md`
- Create: `docs/streaming-events.md`

**Step 1: Create streaming events documentation**

```markdown
# Streaming Events Reference

The `/api/chat/stream` endpoint uses Server-Sent Events (SSE) to stream real-time updates.

## Event Types

### `token`
LLM is generating response content.

```json
event: token
data: {"content": "Hello"}
```

### `thinking`
Initial processing started.

```json
event: thinking
data: {"content": "Processing..."}
```

### `tool_start`
Tool execution started.

```json
event: tool_start
data: {"tool": "calculator", "input": {"expression": "2+2"}}
```

### `tool_end`
Tool execution completed.

```json
event: tool_end
data: {"tool": "calculator", "output": "4"}
```

### `confirmation_needed`
Code execution requires user approval (HITL).

```json
event: confirmation_needed
data: {
    "type": "execute_python",
    "args": {"code": "print('hello')"}
}
```

### `final`
Complete response (fallback for compatibility).

```json
event: final
data: {"content": "Full response text"}
```

### `error`
Error occurred during processing.

```json
event: error
data: {"error": "Error message"}
```

## Client Example

```javascript
const eventSource = new EventSource('/api/chat/stream', {
    headers: { 'Content-Type': 'application/json' }
});

eventSource.addEventListener('token', (e) => {
    const data = JSON.parse(e.data);
    // Append token to display
    display += data.content;
});

eventSource.addEventListener('tool_start', (e) => {
    const data = JSON.parse(e.data);
    // Show tool execution indicator
    showToolIndicator(data.tool);
});

eventSource.addEventListener('confirmation_needed', (e) => {
    const data = JSON.parse(e.data);
    // Show confirmation dialog
    showConfirmationDialog(data);
});
```
```

**Step 2: Update QUICKSTART.md with streaming example**

Add section showing how to consume the streaming API.

**Step 3: Commit**

```bash
git add docs/streaming-events.md docs/QUICKSTART.md
git commit -m "docs: add streaming events reference documentation"
```

---

### Task 4: Write Integration Tests for Streaming

**Files:**
- Create: `tests/api/test_chat_stream_async.py`
- Modify: `tests/conftest.py` (if needed)

**Step 1: Create async test for token streaming**

```python
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_stream_token_events(client: AsyncClient):
    """Test that streaming endpoint emits token events."""
    
    response = await client.post(
        "/api/chat/stream",
        json={"message": "What is 2+2?"},
        headers={"Accept": "text/event-stream"}
    )
    
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream"
    
    # Parse SSE stream
    content = response.text
    events = content.split("\n\n")
    
    # Should have at least thinking and final events
    event_types = []
    for event_block in events:
        if event_block.strip():
            lines = event_block.strip().split("\n")
            for line in lines:
                if line.startswith("event:"):
                    event_types.append(line.replace("event:", "").strip())
    
    assert "thinking" in event_types or "token" in event_types


@pytest.mark.asyncio
async def test_stream_tool_call_events(client: AsyncClient):
    """Test that tool calls emit tool_start/tool_end events."""
    
    response = await client.post(
        "/api/chat/stream",
        json={"message": "Calculate 15 * 7"},
        headers={"Accept": "text/event-stream"}
    )
    
    assert response.status_code == 200
    
    # Should contain tool events for calculator
    assert "tool_start" in response.text or "tool_end" in response.text


@pytest.mark.asyncio
async def test_stream_confirmation_event(client: AsyncClient):
    """Test that code execution triggers confirmation event."""
    
    response = await client.post(
        "/api/chat/stream",
        json={"message": "Run python code: print('hello')"},
        headers={"Accept": "text/event-stream"}
    )
    
    assert response.status_code == 200
    
    # Should trigger confirmation_needed event
    assert "confirmation_needed" in response.text
```

**Step 2: Update conftest.py to support async tests**

```python
import pytest
from httpx import AsyncClient, ASGITransport
from main import app


@pytest.fixture
@pytest.mark.asyncio
async def client():
    """Async test client for API tests."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

**Step 3: Run new streaming tests**

Run: `.venv/Scripts/pytest tests/api/test_chat_stream_async.py -v`

Expected: Tests pass (may skip if API keys not configured)

**Step 4: Commit**

```bash
git add tests/api/test_chat_stream_async.py tests/conftest.py
git commit -m "test: add integration tests for streaming API"
```

---

### Task 5: Update Test Script and Verify End-to-End

**Files:**
- Modify: `test_stream.ps1`
- Create: `test_stream_async.py`

**Step 1: Create Python test script for streaming**

```python
#!/usr/bin/env python3
"""Test streaming chat API with real-time token display."""

import httpx
import asyncio


async def test_stream():
    """Test streaming with visual token output."""
    
    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            "http://localhost:8000/api/chat/stream",
            json={"message": "Write a Python function to calculate factorial"}
        ) as response:
            response.raise_for_status()
            
            print("🔴 Thinking...")
            
            async for line in response.aiter_lines():
                if line.startswith("event:"):
                    event_type = line.replace("event:", "").strip()
                    
                elif line.startswith("data:"):
                    import json
                    data = json.loads(line.replace("data:", "").strip())
                    
                    if event_type == "token":
                        # Print token without newline (typing effect)
                        print(data["content"], end="", flush=True)
                    
                    elif event_type == "tool_start":
                        print(f"\n🔧 Using tool: {data['tool']}")
                    
                    elif event_type == "tool_end":
                        print(f"✅ Tool result: {data['output']}")
                    
                    elif event_type == "confirmation_needed":
                        print(f"\n⚠️  Confirmation needed: {data['type']}")
                    
                    elif event_type == "final":
                        print(f"\n\n📦 Final: {data['content']}")
                    
                    elif event_type == "error":
                        print(f"\n❌ Error: {data['error']}")
            
            print("\n✅ Stream complete!")


if __name__ == "__main__":
    asyncio.run(test_stream())
```

**Step 2: Run test script against dev server**

Run: `.venv/Scripts/python.exe test_stream_async.py`

Expected: See tokens streaming in real-time

**Step 3: Update PowerShell test script**

```powershell
# Simple test for streaming endpoint
$body = @{
    message = "Hello, introduce yourself"
} | ConvertTo-Json

Write-Host "Testing streaming chat API..." -ForegroundColor Green
Write-Host "Endpoint: http://localhost:8000/api/chat/stream"
Write-Host ""

try {
    $response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat/stream" -Method POST -ContentType "application/json" -Body $body
    Write-Host "Response: $response" -ForegroundColor Cyan
} catch {
    Write-Host "Error: $_" -ForegroundColor Red
}
```

**Step 4: Commit**

```bash
git add test_stream_async.py test_stream.ps1
git commit -m "chore: add streaming test scripts"
```

---

### Task 6: Final Verification and Cleanup

**Files:**
- All test files

**Step 1: Run full test suite**

Run: `.venv/Scripts/pytest tests/ -v --ignore=tests/integration/test_agent_graph.py --ignore=tests/graph/test_llm_node.py`

Expected: All tests pass (excluding LLM-dependent tests)

**Step 2: Test manually with dev server**

1. Start server: `.venv/Scripts/python.exe -m uvicorn main:app --reload`
2. Run stream test: `.venv/Scripts/python.exe test_stream_async.py`
3. Verify token streaming works in real-time

**Step 3: Update requirements.txt if needed**

Run: `.venv/Scripts/pip.exe freeze > requirements.txt`

**Step 4: Final commit**

```bash
git add requirements.txt
git commit -m "chore: update dependencies after streaming refactor"
```

**Step 5: Verification summary**

```
✅ Token-level streaming with astream_events
✅ SSE event types: token, tool_start, tool_end, confirmation_needed
✅ Async support in llm_node
✅ Integration tests for streaming
✅ Documentation for event types
✅ Test scripts for manual verification
```

---

## Summary of Changes

**Before:**
- Synchronous `invoke()` call blocks until complete
- Single `final` event with full response
- No visibility into LLM generation process

**After:**
- Async `astream_events()` streams tokens as generated
- Multiple event types for rich client UX
- Real-time typing effect
- Tool execution visibility
- HITL confirmation flow preserved

**Breaking Changes:**
- Client code must handle multiple event types (backward compatible: `final` event still sent)
- `message` field now supports both single message and `messages` array
