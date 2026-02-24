# Document Extractor Agent MVP Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a FastAPI + LangGraph Agent framework with Skill system and document extraction capability.

**Architecture:** FastAPI web layer → LangGraph state machine → Tools layer → Skill scripts. Core flow: LLM receives message → decides to call tools → Tool Node executes → Code Executor handles HITL confirmation → returns results.

**Tech Stack:** FastAPI, LangGraph, LangChain, python-docx, openpyxl, SSE for streaming.

---

## Phase 0: Project Scaffolding (0.5 day)

### Task 1: Create Directory Structure

**Files:**
- Create: `main.py`
- Create: `config.py`
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `graph/__init__.py`
- Create: `api/__init__.py`
- Create: `tools/__init__.py`
- Create: `skills/.gitkeep`
- Create: `logs/.gitkeep`

**Step 1: Create all directories and files**

```bash
mkdir -p graph api tools skills logs
touch main.py config.py requirements.txt .env.example
touch graph/__init__.py api/__init__.py tools/__init__.py
touch skills/.gitkeep logs/.gitkeep
```

Expected: Empty scaffold created.

**Step 2: Verify structure**

```bash
dir /b /s
```

Expected: List shows all created files and directories.

**Step 3: Commit**

```bash
git add .
git commit -m "chore: create initial project scaffold"
```

---

### Task 2: Define Dependencies

**Files:**
- Modify: `requirements.txt`

**Step 1: Write requirements.txt**

```text
fastapi==0.109.0
uvicorn[standard]==0.27.0
langchain==0.1.0
langchain-core==0.1.0
langgraph==0.0.10
python-docx==1.1.0
openpyxl==3.1.2
python-dotenv==1.0.0
pydantic==2.5.0
pydantic-settings==2.1.0
```

**Step 2: Install dependencies**

```bash
pip install -r requirements.txt
```

Expected: All packages installed successfully.

**Step 3: Commit**

```bash
git add requirements.txt
git commit -m "chore: add project dependencies"
```

---

### Task 3: Configuration Setup

**Files:**
- Modify: `.env.example`
- Modify: `config.py`

**Step 1: Write .env.example**

```text
# LLM Provider Configuration
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_api_key_here

# Optional: Other providers
QWEN_API_KEY=
VOLCANO_API_KEY=

# Server Configuration
HOST=127.0.0.1
PORT=8000

# Skills Directory
SKILLS_DIR=skills
```

**Step 2: Write config.py**

```python
from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # LLM Provider
    llm_provider: str = "deepseek"
    deepseek_api_key: str = ""
    qwen_api_key: str = ""
    volcano_api_key: str = ""
    
    # Server
    host: str = "127.0.0.1"
    port: int = 8000
    
    # Skills
    skills_dir: Path = Path("skills")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
```

**Step 3: Copy .env.example to .env**

```bash
copy .env.example .env
```

**Step 4: Commit**

```bash
git add .env.example config.py .env
git commit -m "feat: add configuration management"
```

---

## Phase 1: Core Framework (2-3 days)

### Task 4: Define Agent State

**Files:**
- Create: `graph/state.py`
- Test: `tests/graph/test_state.py`

**Step 1: Create tests directory**

```bash
mkdir -p tests/graph
touch tests/__init__.py
```

**Step 2: Write test for AgentState**

```python
# tests/graph/test_state.py
from graph.state import AgentState


def test_agent_state_initialization():
    state = AgentState(
        messages=[],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    assert state["messages"] == []
    assert state["active_skills"] == []
    assert state["pending_confirmation"] is None


def test_agent_state_with_messages():
    from langchain_core.messages import HumanMessage
    
    state = AgentState(
        messages=[HumanMessage(content="Hello")],
        active_skills=["document_extractor"],
        pending_confirmation=None,
        confirmation_result=None
    )
    assert len(state["messages"]) == 1
    assert "document_extractor" in state["active_skills"]
```

**Step 3: Write AgentState implementation**

```python
# graph/state.py
from typing import Annotated, TypedDict, Sequence
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State for the document extractor agent."""
    
    messages: Annotated[Sequence[BaseMessage], add_messages]
    active_skills: list[str]
    pending_confirmation: dict | None
    confirmation_result: dict | None
```

**Step 4: Run test**

```bash
pytest tests/graph/test_state.py -v
```

Expected: Both tests PASS.

**Step 5: Commit**

```bash
git add graph/state.py tests/graph/test_state.py
git commit -m "feat: define AgentState for LangGraph"
```

---

### Task 5: Implement LLM Node

**Files:**
- Create: `graph/nodes.py`
- Create: `graph/llm.py`
- Test: `tests/graph/test_llm_node.py`

**Step 1: Create LLM factory**

```python
# graph/llm.py
from langchain_openai import ChatOpenAI
from config import settings


def get_llm():
    """Get LLM instance based on provider configuration."""
    
    if settings.llm_provider == "deepseek":
        # DeepSeek uses OpenAI-compatible API
        return ChatOpenAI(
            openai_api_key=settings.deepseek_api_key,
            openai_api_base="https://api.deepseek.com/v1",
            model="deepseek-chat",
            temperature=0,
            streaming=True
        )
    elif settings.llm_provider == "qwen":
        return ChatOpenAI(
            openai_api_key=settings.qwen_api_key,
            openai_api_base="https://dashscope.aliyuncs.com/compatible-mode/v1",
            model="qwen-turbo",
            temperature=0,
            streaming=True
        )
    else:
        raise ValueError(f"Unknown provider: {settings.llm_provider}")
```

**Step 2: Add langchain-openai to requirements**

```bash
echo "langchain-openai==0.0.5" >> requirements.txt
pip install langchain-openai==0.0.5
```

**Step 3: Write test for LLM node**

```python
# tests/graph/test_llm_node.py
import pytest
from graph.llm import get_llm


def test_get_llm_returns_instance():
    llm = get_llm()
    assert llm is not None
    assert hasattr(llm, "invoke")


def test_get_llm_streams():
    llm = get_llm()
    # Test streaming capability
    chunks = list(llm.stream("Hello"))
    assert len(chunks) > 0
```

**Step 4: Implement LLM Node**

```python
# graph/nodes.py
from typing import TypedDict
from graph.state import AgentState
from graph.llm import get_llm


def llm_node(state: AgentState) -> dict:
    """
    LLM Node: Calls the model with current messages and bound tools.
    
    Returns:
        dict with updated messages (including AI response and tool calls)
    """
    llm = get_llm()
    
    # Get last message to check if tools need to be bound
    messages = state["messages"]
    
    # Call LLM with messages
    response = llm.invoke(messages)
    
    return {
        "messages": [response]
    }
```

**Step 5: Run tests**

```bash
pytest tests/graph/test_llm_node.py -v
```

Expected: Tests PASS (requires valid API key).

**Step 6: Commit**

```bash
git add graph/llm.py graph/nodes.py tests/graph/test_llm_node.py requirements.txt
git commit -m "feat: implement LLM node with provider support"
```

---

### Task 6: Implement Tool Node

**Files:**
- Modify: `graph/nodes.py`
- Create: `tools/builtin_tools.py`
- Test: `tests/graph/test_tool_node.py`

**Step 1: Create builtin tools**

```python
# tools/builtin_tools.py
from langchain_core.tools import tool
from datetime import datetime


@tool
def calculator(expression: str) -> str:
    """Safe mathematical calculation using AST parsing."""
    import ast
    import operator
    
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    
    def eval_expr(node):
        if isinstance(node, ast.Num):
            return node.n
        elif isinstance(node, ast.BinOp):
            left = eval_expr(node.left)
            right = eval_expr(node.right)
            return operators[type(node.op)](left, right)
        else:
            raise ValueError("Invalid expression")
    
    tree = ast.parse(expression, mode='eval')
    return str(eval_expr(tree.body))


@tool
def get_current_time() -> str:
    """Get current time."""
    return datetime.now().strftime("%H:%M:%S")


@tool
def get_current_date() -> str:
    """Get current date with weekday."""
    return datetime.now().strftime("%Y-%m-%d %A")
```

**Step 2: Update nodes.py with Tool Node**

```python
# graph/nodes.py (update)
from typing import TypedDict
from graph.state import AgentState
from graph.llm import get_llm
from tools.builtin_tools import calculator, get_current_time, get_current_date


# Bind tools to LLM
def get_llm_with_tools():
    llm = get_llm()
    tools = [calculator, get_current_time, get_current_date]
    return llm.bind_tools(tools)


def llm_node(state: AgentState) -> dict:
    """LLM Node: Calls model with bound tools."""
    llm = get_llm_with_tools()
    messages = state["messages"]
    
    response = llm.invoke(messages)
    
    return {
        "messages": [response]
    }


def tool_node(state: AgentState) -> dict:
    """
    Tool Node: Executes tool calls from LLM response.
    
    For code execution tools, returns pending_confirmation instead of executing.
    """
    from langchain_core.messages import ToolMessage
    
    messages = state["messages"]
    last_message = messages[-1]
    
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
    
    results = []
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]
        
        # Check if this is a code execution tool (needs HITL)
        if tool_name in ["execute_python", "execute_node", "execute_shell"]:
            # Return pending confirmation
            return {
                "pending_confirmation": {
                    "type": tool_name,
                    "args": tool_args,
                    "tool_call_id": tool_id
                }
            }
        
        # Execute builtin tools
        if tool_name == "calculator":
            result = calculator.invoke(tool_args)
        elif tool_name == "get_current_time":
            result = get_current_time.invoke(tool_args)
        elif tool_name == "get_current_date":
            result = get_current_date.invoke(tool_args)
        else:
            result = f"Unknown tool: {tool_name}"
        
        results.append(
            ToolMessage(content=str(result), tool_call_id=tool_id)
        )
    
    return {
        "messages": results
    }
```

**Step 3: Write test**

```python
# tests/graph/test_tool_node.py
from graph.nodes import tool_node
from graph.state import AgentState
from langchain_core.messages import AIMessage


def test_tool_node_executes_calculator():
    state = AgentState(
        messages=[
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "calculator",
                    "args": {"expression": "2 + 2"},
                    "id": "call_1"
                }]
            )
        ],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = tool_node(state)
    assert "messages" in result
    assert len(result["messages"]) == 1


def test_tool_node_pending_for_code_execution():
    state = AgentState(
        messages=[
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "execute_python",
                    "args": {"code": "print('hello')"},
                    "id": "call_1"
                }]
            )
        ],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = tool_node(state)
    assert result["pending_confirmation"] is not None
    assert result["pending_confirmation"]["type"] == "execute_python"
```

**Step 4: Run tests**

```bash
pytest tests/graph/test_tool_node.py -v
```

Expected: Both tests PASS.

**Step 5: Commit**

```bash
git add graph/nodes.py tools/builtin_tools.py tests/graph/test_tool_node.py
git commit -m "feat: implement Tool Node with HITL support"
```

---

### Task 7: Build LangGraph State Machine

**Files:**
- Create: `graph/agent_graph.py`
- Test: `tests/graph/test_agent_graph.py`

**Step 1: Implement state machine**

```python
# graph/agent_graph.py
from langgraph.graph import StateGraph, END
from graph.state import AgentState
from graph.nodes import llm_node, tool_node


def create_agent_graph():
    """Create the LangGraph state machine."""
    
    builder = StateGraph(AgentState)
    
    # Add nodes
    builder.add_node("llm", llm_node)
    builder.add_node("tool", tool_node)
    
    # Set entry point
    builder.set_entry_point("llm")
    
    # Add edges
    def should_continue(state: AgentState):
        """Determine next step based on LLM response."""
        messages = state["messages"]
        last_message = messages[-1]
        
        # Check if there are tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            # Check if any tool call needs confirmation
            for tool_call in last_message.tool_calls:
                if tool_call["name"] in ["execute_python", "execute_node", "execute_shell"]:
                    return "tool"  # Go to tool node for pending confirmation
            
            return "tool"  # Normal tool execution
        
        return END  # No more tools, end conversation
    
    builder.add_conditional_edges(
        "llm",
        should_continue,
        {
            "tool": "tool",
            END: END
        }
    )
    
    # After tool execution, go back to LLM
    builder.add_edge("tool", "llm")
    
    return builder.compile()


# Create graph instance
agent_graph = create_agent_graph()
```

**Step 2: Write test**

```python
# tests/graph/test_agent_graph.py
from graph.agent_graph import agent_graph
from graph.state import AgentState
from langchain_core.messages import HumanMessage


def test_agent_graph_responds_to_message():
    state = AgentState(
        messages=[HumanMessage(content="Hello, who are you?")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = agent_graph.invoke(state)
    assert "messages" in result
    assert len(result["messages"]) > 0


def test_agent_graph_uses_calculator():
    state = AgentState(
        messages=[HumanMessage(content="What is 2 + 2?")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = agent_graph.invoke(state)
    assert "messages" in result
    # Should have: human message → AI tool call → tool result → AI response
    assert len(result["messages"]) >= 2
```

**Step 3: Run tests**

```bash
pytest tests/graph/test_agent_graph.py -v
```

Expected: Tests PASS.

**Step 4: Commit**

```bash
git add graph/agent_graph.py tests/graph/test_agent_graph.py
git commit -m "feat: build LangGraph state machine"
```

---

### Task 8: Implement SSE Streaming API

**Files:**
- Create: `api/chat.py`
- Modify: `main.py`
- Test: `tests/api/test_chat.py`

**Step 1: Implement SSE streaming**

```python
# api/chat.py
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
    
    # Initial state
    state = AgentState(
        messages=[HumanMessage(content=message)],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    # Send thinking event
    yield f"event: thinking\ndata: {json.dumps({'content': 'Processing...'})}\n\n"
    
    # Process through graph
    try:
        result = agent_graph.invoke(state)
        
        # Extract final response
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
```

**Step 2: Update main.py**

```python
# main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings
from api.chat import router as chat_router

app = FastAPI(title="Document Extractor Agent")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(chat_router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )
```

**Step 3: Update requirements.txt with sse-starlette**

```bash
echo "sse-starlette==1.6.5" >> requirements.txt
pip install sse-starlette==1.6.5
```

**Step 4: Write test**

```python
# tests/api/test_chat.py
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_chat_stream_endpoint():
    response = client.post(
        "/api/chat/stream",
        json={"message": "Hello"}
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
```

**Step 5: Run tests**

```bash
pytest tests/api/test_chat.py -v
```

Expected: Tests PASS.

**Step 6: Commit**

```bash
git add api/chat.py main.py tests/api/test_chat.py requirements.txt
git commit -m "feat: implement SSE streaming chat API"
```

---

## Phase 2: Code Execution Tools (1-2 days)

### Task 9: Implement Code Executors

**Files:**
- Create: `tools/code_executors.py`
- Test: `tests/tools/test_code_executors.py`

**Step 1: Implement code executors**

```python
# tools/code_executors.py
from langchain_core.tools import tool
import subprocess
import tempfile
import os
from pathlib import Path


@tool
def execute_python(code: str, file_path: str | None = None) -> dict:
    """
    Execute Python code. Returns pending status for HITL confirmation.
    
    Args:
        code: Python code to execute
        file_path: Optional path to save code before execution
    """
    return {
        "status": "pending",
        "type": "python",
        "code": code,
        "file_path": file_path
    }


@tool
def execute_node(code: str) -> dict:
    """
    Execute Node.js code. Returns pending status for HITL confirmation.
    """
    return {
        "status": "pending",
        "type": "node",
        "code": code
    }


@tool
def execute_shell(command: str) -> dict:
    """
    Execute shell command. Returns pending status for HITL confirmation.
    
    Security: Dangerous commands will be flagged for critical-level confirmation.
    """
    dangerous_keywords = ["rm -rf", "del /f", "format", "rmdir /s"]
    is_dangerous = any(kw in command.lower() for kw in dangerous_keywords)
    
    return {
        "status": "pending",
        "type": "shell",
        "command": command,
        "is_dangerous": is_dangerous
    }


def actually_execute_python(code: str, timeout: int = 60) -> str:
    """Actually execute Python code (called after HITL confirmation)."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(code)
        temp_file = f.name
    
    try:
        result = subprocess.run(
            ["python", temp_file],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.getcwd()
        )
        
        if result.returncode != 0:
            return f"Error: {result.stderr}"
        
        return result.stdout or "Execution successful (no output)"
    
    except subprocess.TimeoutExpired:
        return "Error: Execution timeout"
    finally:
        os.unlink(temp_file)


def actually_execute_shell(command: str, timeout: int = 60) -> str:
    """Actually execute shell command (called after HITL confirmation)."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.getcwd()
        )
        
        if result.returncode != 0:
            return f"Error: {result.stderr}"
        
        return result.stdout or "Command executed successfully"
    
    except subprocess.TimeoutExpired:
        return "Error: Command timeout"
```

**Step 2: Update nodes.py to register code executors**

```python
# graph/nodes.py (update imports)
from tools.code_executors import (
    execute_python,
    execute_node,
    execute_shell,
    actually_execute_python,
    actually_execute_shell
)

# Update get_llm_with_tools
def get_llm_with_tools():
    llm = get_llm()
    tools = [
        calculator,
        get_current_time,
        get_current_date,
        execute_python,
        execute_node,
        execute_shell
    ]
    return llm.bind_tools(tools)
```

**Step 3: Write test**

```python
# tests/tools/test_code_executors.py
from tools.code_executors import (
    execute_python,
    actually_execute_python,
    execute_shell,
    actually_execute_shell
)


def test_execute_python_returns_pending():
    result = execute_python.invoke({"code": "print('hello')"})
    assert result["status"] == "pending"
    assert result["type"] == "python"


def test_actually_execute_python():
    result = actually_execute_python("print('hello from python')")
    assert "hello from python" in result


def test_execute_shell_returns_pending():
    result = execute_shell.invoke({"command": "echo hello"})
    assert result["status"] == "pending"


def test_actually_execute_shell():
    result = actually_execute_shell("echo hello")
    assert "hello" in result
```

**Step 4: Run tests**

```bash
pytest tests/tools/test_code_executors.py -v
```

Expected: Tests PASS.

**Step 5: Commit**

```bash
git add tools/code_executors.py tests/tools/test_code_executors.py graph/nodes.py
git commit -m "feat: implement code execution tools with HITL"
```

---

### Task 10: Implement Code Executor Node and Confirm API

**Files:**
- Modify: `graph/nodes.py`
- Create: `api/execute.py`
- Test: `tests/api/test_execute.py`

**Step 1: Add Code Executor Node**

```python
# graph/nodes.py (add new function)
from tools.code_executors import actually_execute_python, actually_execute_shell
from langchain_core.messages import ToolMessage


def code_executor_node(state: AgentState) -> dict:
    """
    Code Executor Node: Executes code after HITL confirmation.
    
    This node is called when user confirms code execution.
    """
    confirmation_result = state.get("confirmation_result")
    
    if not confirmation_result or not confirmation_result.get("approved"):
        # User rejected, return error message
        return {
            "messages": [
                ToolMessage(
                    content="Code execution rejected by user",
                    tool_call_id=confirmation_result.get("tool_call_id", "unknown")
                )
            ]
        }
    
    # Execute the code
    pending = state["pending_confirmation"]
    exec_type = pending["type"]
    
    if exec_type == "execute_python":
        result = actually_execute_python(pending["args"]["code"])
    elif exec_type == "execute_shell":
        result = actually_execute_shell(pending["args"]["command"])
    elif exec_type == "execute_node":
        result = "Node.js execution not yet implemented"
    else:
        result = f"Unknown execution type: {exec_type}"
    
    return {
        "messages": [
            ToolMessage(
                content=result,
                tool_call_id=pending["tool_call_id"]
            )
        ],
        "pending_confirmation": None,
        "confirmation_result": None
    }
```

**Step 2: Update agent_graph.py with Code Executor**

```python
# graph/agent_graph.py (update)
from graph.nodes import llm_node, tool_node, code_executor_node


def create_agent_graph():
    builder = StateGraph(AgentState)
    
    # Add nodes
    builder.add_node("llm", llm_node)
    builder.add_node("tool", tool_node)
    builder.add_node("code_executor", code_executor_node)
    
    builder.set_entry_point("llm")
    
    def should_continue(state: AgentState):
        messages = state["messages"]
        last_message = messages[-1]
        
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tool"
        
        return END
    
    builder.add_conditional_edges(
        "llm",
        should_continue,
        {"tool": "tool", END: END}
    )
    
    def after_tool(state: AgentState):
        """After tool execution, check if waiting for confirmation."""
        if state.get("pending_confirmation"):
            return "wait_confirmation"
        return "llm"
    
    builder.add_conditional_edges(
        "tool",
        after_tool,
        {
            "wait_confirmation": "code_executor",
            "llm": "llm"
        }
    )
    
    # After code executor, go back to LLM
    builder.add_edge("code_executor", "llm")
    
    return builder.compile()
```

**Step 3: Create execute API**

```python
# api/execute.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import uuid

router = APIRouter(prefix="/api/execute", tags=["execute"])

# Store pending confirmations (in-memory for MVP)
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
    
    # In a real implementation, this would trigger graph continuation
    # For MVP, we store the result and the graph polls for it
    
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
```

**Step 4: Write test**

```python
# tests/api/test_execute.py
from fastapi.testclient import TestClient
from main import app
from api.execute import pending_confirmations

client = TestClient(app)


def test_confirm_execution_not_found():
    response = client.post(
        "/api/execute/confirm",
        json={
            "confirmation_id": "nonexistent",
            "approved": True
        }
    )
    assert response.status_code == 404


def test_get_pending_none():
    response = client.get("/api/execute/pending/test-session")
    assert response.status_code == 200
    assert response.json()["status"] == "none"
```

**Step 5: Register router in main.py**

```python
# main.py (update)
from api.execute import router as execute_router

app.include_router(execute_router)
```

**Step 6: Run tests**

```bash
pytest tests/api/test_execute.py -v
```

Expected: Tests PASS.

**Step 7: Commit**

```bash
git add graph/nodes.py graph/agent_graph.py api/execute.py tests/api/test_execute.py main.py
git commit -m "feat: implement Code Executor Node and confirm API"
```

---

## Phase 3: Skill System (1-2 days)

### Task 11: Implement System Tools

**Files:**
- Create: `tools/system_tools.py`
- Create: `skills/loader.py`
- Test: `tests/tools/test_system_tools.py`

**Step 1: Implement Skill loader**

```python
# skills/loader.py
from pathlib import Path
import yaml
from config import settings


class SkillLoader:
    """Load and manage Skills."""
    
    def __init__(self):
        self.skills_dir = settings.skills_dir
        self.skill_cache: dict[str, dict] = {}
    
    def scan_skills(self) -> list[dict]:
        """Scan skills directory and return list of skill metadata."""
        skills = []
        
        if not self.skills_dir.exists():
            self.skills_dir.mkdir(parents=True, exist_ok=True)
            return skills
        
        for skill_dir in self.skills_dir.iterdir():
            if not skill_dir.is_dir():
                continue
            
            skill_md = skill_dir / "SKILL.md"
            if not skill_md.exists():
                continue
            
            # Parse YAML frontmatter
            content = skill_md.read_text(encoding="utf-8")
            metadata = self._parse_frontmatter(content)
            
            if metadata:
                skills.append({
                    "name": metadata.get("name", skill_dir.name),
                    "description": metadata.get("description", ""),
                    "version": metadata.get("version", "1.0.0"),
                    "path": str(skill_dir)
                })
        
        self.skill_cache = {s["name"]: s for s in skills}
        return skills
    
    def load_skill(self, skill_name: str) -> str:
        """Load full SOP for a skill."""
        skill_path = self.skills_dir / skill_name / "SKILL.md"
        
        if not skill_path.exists():
            return f"Error: Skill '{skill_name}' not found"
        
        content = skill_path.read_text(encoding="utf-8")
        
        # Return full content (YAML + Markdown)
        return content
    
    def read_resource(self, skill_name: str, resource_path: str) -> str:
        """Read a resource file from a skill."""
        resource_full_path = self.skills_dir / skill_name / resource_path
        
        if not resource_full_path.exists():
            return f"Error: Resource '{resource_path}' not found in skill '{skill_name}'"
        
        return resource_full_path.read_text(encoding="utf-8")
    
    def _parse_frontmatter(self, content: str) -> dict:
        """Parse YAML frontmatter from Markdown."""
        if not content.startswith("---"):
            return {}
        
        parts = content.split("---", 2)
        if len(parts) < 3:
            return {}
        
        try:
            return yaml.safe_load(parts[1])
        except yaml.YAMLError:
            return {}


# Global instance
skill_loader = SkillLoader()
```

**Step 2: Install PyYAML**

```bash
echo "pyyaml==6.0.1" >> requirements.txt
pip install pyyaml==6.0.1
```

**Step 3: Implement system tools**

```python
# tools/system_tools.py
from langchain_core.tools import tool
from skills.loader import skill_loader


@tool
def load_skill(skill_name: str) -> str:
    """
    Load a skill's full SOP manual.
    
    Args:
        skill_name: Name of the skill to load
    """
    return skill_loader.load_skill(skill_name)


@tool
def read_resource(skill_name: str, resource_path: str) -> str:
    """
    Read a reference document from a skill.
    
    Args:
        skill_name: Name of the skill
        resource_path: Relative path to the resource
    """
    return skill_loader.read_resource(skill_name, resource_path)


@tool
def run_script(skill_name: str, script_name: str, args: dict | None = None) -> dict:
    """
    Run a script from a skill (requires HITL confirmation).
    
    Args:
        skill_name: Name of the skill
        script_name: Script filename (e.g., "scripts/extract.py")
        args: Arguments to pass to the script
    """
    from tools.code_executors import execute_python
    
    # Get script path
    from config import settings
    script_path = settings.skills_dir / skill_name / script_name
    
    if not script_path.exists():
        return {"error": f"Script '{script_name}' not found in skill '{skill_name}'"}
    
    # Read script content
    script_content = script_path.read_text(encoding="utf-8")
    
    # Inject args as variables
    if args:
        arg_injection = "\n".join([f"{k} = {repr(v)}" for k, v in args.items()])
        script_content = arg_injection + "\n\n" + script_content
    
    return execute_python.invoke({"code": script_content, "file_path": str(script_path)})
```

**Step 4: Write test**

```python
# tests/tools/test_system_tools.py
from tools.system_tools import load_skill, read_resource, run_script
from skills.loader import skill_loader


def test_load_skill_not_found():
    result = load_skill.invoke({"skill_name": "nonexistent"})
    assert "not found" in result


def test_read_resource_not_found():
    result = read_resource.invoke({
        "skill_name": "test",
        "resource_path": "missing.md"
    })
    assert "not found" in result
```

**Step 5: Run tests**

```bash
pytest tests/tools/test_system_tools.py -v
```

Expected: Tests PASS.

**Step 6: Commit**

```bash
git add tools/system_tools.py skills/loader.py tests/tools/test_system_tools.py requirements.txt
git commit -m "feat: implement Skill system tools"
```

---

### Task 12: Implement Skill Management API

**Files:**
- Create: `api/skills.py`
- Test: `tests/api/test_skills.py`

**Step 1: Implement Skills API**

```python
# api/skills.py
from fastapi import APIRouter
from skills.loader import skill_loader

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("")
async def list_skills():
    """Get list of all available skills (metadata only)."""
    skills = skill_loader.scan_skills()
    return {"skills": skills}


@router.get("/{skill_name}")
async def get_skill(skill_name: str):
    """Get full skill details including SOP."""
    sop = skill_loader.load_skill(skill_name)
    return {"skill_name": skill_name, "sop": sop}


@router.post("/refresh-all")
async def refresh_skills():
    """Rescan all skills from directory."""
    skills = skill_loader.scan_skills()
    return {"skills": skills, "message": f"Loaded {len(skills)} skills"}
```

**Step 2: Register router in main.py**

```python
# main.py (update)
from api.skills import router as skills_router

app.include_router(skills_router)
```

**Step 3: Write test**

```python
# tests/api/test_skills.py
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_list_skills_empty():
    response = client.get("/api/skills")
    assert response.status_code == 200
    data = response.json()
    assert "skills" in data


def test_get_skill_not_found():
    response = client.get("/api/skills/nonexistent")
    assert response.status_code == 200  # Returns error message in SOP field
```

**Step 4: Run tests**

```bash
pytest tests/api/test_skills.py -v
```

Expected: Tests PASS.

**Step 5: Commit**

```bash
git add api/skills.py tests/api/test_skills.py main.py
git commit -m "feat: implement Skill management API"
```

---

### Task 13: Update Tool Node to Use System Tools

**Files:**
- Modify: `graph/nodes.py`
- Test: `tests/graph/test_skill_tools.py`

**Step 1: Update tool_node to handle system tools**

```python
# graph/nodes.py (update tool_node function)
from tools.system_tools import load_skill, read_resource, run_script


def tool_node(state: AgentState) -> dict:
    """
    Tool Node: Executes tool calls from LLM response.
    """
    from langchain_core.messages import ToolMessage
    
    messages = state["messages"]
    last_message = messages[-1]
    
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
    
    results = []
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]
        
        # Check if this is a code execution tool (needs HITL)
        if tool_name in ["execute_python", "execute_node", "execute_shell"]:
            return {
                "pending_confirmation": {
                    "type": tool_name,
                    "args": tool_args,
                    "tool_call_id": tool_id
                }
            }
        
        # run_script also needs HITL
        if tool_name == "run_script":
            result = run_script.invoke(tool_args)
            if isinstance(result, dict) and result.get("status") == "pending":
                return {
                    "pending_confirmation": {
                        "type": "run_script",
                        "args": tool_args,
                        "tool_call_id": tool_id,
                        "result": result
                    }
                }
        
        # Execute builtin tools
        if tool_name == "calculator":
            result = calculator.invoke(tool_args)
        elif tool_name == "get_current_time":
            result = get_current_time.invoke(tool_args)
        elif tool_name == "get_current_date":
            result = get_current_date.invoke(tool_args)
        elif tool_name == "load_skill":
            result = load_skill.invoke(tool_args)
        elif tool_name == "read_resource":
            result = read_resource.invoke(tool_args)
        elif tool_name == "run_script":
            result = result  # Already executed above
        else:
            result = f"Unknown tool: {tool_name}"
        
        results.append(
            ToolMessage(content=str(result), tool_call_id=tool_id)
        )
    
    return {
        "messages": results
    }
```

**Step 2: Update get_llm_with_tools**

```python
# graph/nodes.py (update)
def get_llm_with_tools():
    llm = get_llm()
    tools = [
        calculator,
        get_current_time,
        get_current_date,
        execute_python,
        execute_node,
        execute_shell,
        load_skill,
        read_resource,
        run_script
    ]
    return llm.bind_tools(tools)
```

**Step 3: Write test**

```python
# tests/graph/test_skill_tools.py
from graph.nodes import tool_node
from graph.state import AgentState
from langchain_core.messages import AIMessage


def test_load_skill_tool():
    state = AgentState(
        messages=[
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "load_skill",
                    "args": {"skill_name": "test"},
                    "id": "call_1"
                }]
            )
        ],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = tool_node(state)
    assert "messages" in result
    assert "not found" in result["messages"][0].content
```

**Step 4: Run tests**

```bash
pytest tests/graph/test_skill_tools.py -v
```

Expected: Tests PASS.

**Step 5: Commit**

```bash
git add graph/nodes.py tests/graph/test_skill_tools.py
git commit -m "feat: integrate system tools into Tool Node"
```

---

## Phase 4: Document Extractor Skill (2-3 days)

### Task 14: Create Document Parser Tools

**Files:**
- Create: `tools/document_parser.py`
- Test: `tests/tools/test_document_parser.py`

**Step 1: Install document parsing libraries**

```bash
echo "python-docx==1.1.0" >> requirements.txt
echo "openpyxl==3.1.2" >> requirements.txt
pip install python-docx==1.1.0 openpyxl==3.1.2
```

**Step 2: Implement document parser**

```python
# tools/document_parser.py
from pathlib import Path
from typing import Any


def parse_word_document(file_path: str) -> str:
    """
    Parse Word document and extract text.
    
    Args:
        file_path: Path to .docx file
    
    Returns:
        Extracted text content
    """
    from docx import Document
    
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    doc = Document(path)
    
    # Extract all paragraphs
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    
    # Extract tables
    tables_content = []
    for table in doc.tables:
        for row in table.rows:
            row_text = [cell.text for cell in row.cells]
            tables_content.append(" | ".join(row_text))
    
    return "\n\n".join(["\n".join(paragraphs)] + tables_content)


def parse_excel_file(file_path: str, sheet_name: str | None = None) -> str:
    """
    Parse Excel file and extract data.
    
    Args:
        file_path: Path to .xlsx or .xls file
        sheet_name: Optional sheet name (uses first sheet if not provided)
    
    Returns:
        Extracted content as string
    """
    from openpyxl import load_workbook
    
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    wb = load_workbook(path, data_only=True)
    
    # Select sheet
    if sheet_name:
        ws = wb[sheet_name]
    else:
        ws = wb.active
    
    # Extract all cells
    rows = []
    for row in ws.iter_rows(values_only=True):
        row_text = [str(cell) if cell is not None else "" for cell in row]
        if any(row_text):  # Skip empty rows
            rows.append(" | ".join(row_text))
    
    wb.close()
    return "\n".join(rows)


def extract_fields_from_text(
    text: str,
    fields: list[str],
    llm=None
) -> dict[str, Any]:
    """
    Use LLM to extract predefined fields from text.
    
    Args:
        text: Text content to extract from
        fields: List of field names to extract
        llm: Optional LLM instance (uses default if not provided)
    
    Returns:
        Dictionary of extracted fields
    """
    from graph.llm import get_llm
    
    if llm is None:
        llm = get_llm()
    
    prompt = f"""
Extract the following fields from the text below. If a field is not found, use null.
Return as JSON format.

Fields to extract: {", ".join(fields)}

Text:
{text}

JSON response:
"""
    
    response = llm.invoke(prompt)
    
    # Parse JSON response
    import json
    import re
    
    # Extract JSON from response
    json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
    
    # Fallback: return empty fields
    return {field: None for field in fields}
```

**Step 3: Write test**

```python
# tests/tools/test_document_parser.py
import tempfile
from pathlib import Path
from tools.document_parser import parse_word_document, parse_excel_file


def test_parse_word_document():
    # Create a temp docx
    from docx import Document
    with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
        doc = Document()
        doc.add_paragraph("Test paragraph")
        doc.save(f.name)
        temp_path = f.name
    
    try:
        result = parse_word_document(temp_path)
        assert "Test paragraph" in result
    finally:
        Path(temp_path).unlink()


def test_parse_excel_file():
    from openpyxl import Workbook
    with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as f:
        wb = Workbook()
        ws = wb.active
        ws['A1'] = "Name"
        ws['B1'] = "Value"
        ws['A2'] = "Test"
        ws['B2'] = "123"
        wb.save(f.name)
        temp_path = f.name
    
    try:
        result = parse_excel_file(temp_path)
        assert "Name" in result
        assert "Test" in result
    finally:
        Path(temp_path).unlink()
```

**Step 4: Run tests**

```bash
pytest tests/tools/test_document_parser.py -v
```

Expected: Tests PASS.

**Step 5: Commit**

```bash
git add tools/document_parser.py tests/tools/test_document_parser.py requirements.txt
git commit -m "feat: implement document parser for Word and Excel"
```

---

### Task 15: Create Document Extractor Skill

**Files:**
- Create: `skills/document_extractor/SKILL.md`
- Create: `skills/document_extractor/scripts/extract.py`
- Create: `skills/document_extractor/references/fields.yaml`

**Step 1: Create skill directory structure**

```bash
mkdir -p skills/document_extractor/scripts
mkdir -p skills/document_extractor/references
```

**Step 2: Create SKILL.md**

```markdown
---
name: document_extractor
description: Extract predefined fields from Word and Excel documents.
version: 1.0.0
runtime: python
---

# Document Extractor Skill SOP

You are a document extraction specialist. Follow this workflow exactly:

## Predefined Fields

The following fields are available for extraction:
- company_name (公司名称)
- amount (金额)
- date (日期)
- document_type (文档类型)
- contact_person (联系人)

## Step 1: Validate File Path

Check that the user has provided a valid file path. The path should point to a .docx or .xlsx file.

If the path is missing or invalid, ask the user to provide it.

## Step 2: Parse Document

Call `read_resource` is NOT needed for this skill. Instead, you will use the embedded extract.py script.

## Step 3: Run Extraction Script

Call `run_script` with:
- skill_name: "document_extractor"
- script_name: "scripts/extract.py"
- args: {"file_path": "<user provided path>", "fields": ["company_name", "amount", "date", "document_type", "contact_person"]}

Wait for user confirmation (HITL).

## Step 4: Process Results

The script returns extracted fields as JSON. Present the results to the user in a clear format.

## Step 5: Offer Export Options

Ask the user if they want to export results as:
- Excel file
- JSON file

If they choose Excel, call `run_script` again with export parameters.

## Error Handling

- If file not found: Tell user to check the file path
- If parsing fails: Report the specific error
- If field extraction fails: Return null for that field, continue with others

## Available Tools

| Tool | Usage |
|------|-------|
| `run_script("document_extractor", "scripts/extract.py", {...})` | Execute extraction |
```

**Step 3: Create fields.yaml**

```yaml
# skills/document_extractor/references/fields.yaml

fields:
  - name: company_name
    description: 公司名称
    type: string
    required: false

  - name: amount
    description: 金额
    type: string
    required: false

  - name: date
    description: 日期
    type: string
    required: false

  - name: document_type
    description: 文档类型
    type: string
    required: false

  - name: contact_person
    description: 联系人
    type: string
    required: false

output_formats:
  - excel
  - json
```

**Step 4: Create extract.py script**

```python
# skills/document_extractor/scripts/extract.py
"""
Document extraction script.

This script is called by the Skill system to extract predefined fields
from Word or Excel documents.
"""
import json
import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from tools.document_parser import (
    parse_word_document,
    parse_excel_file,
    extract_fields_from_text
)


def extract(file_path: str, fields: list[str]) -> dict:
    """
    Extract fields from a document.
    
    Args:
        file_path: Path to the document
        fields: List of field names to extract
    
    Returns:
        Dictionary with extracted fields
    """
    path = Path(file_path)
    
    if not path.exists():
        return {"error": f"File not found: {file_path}"}
    
    # Parse based on file extension
    try:
        if path.suffix.lower() == ".docx":
            text = parse_word_document(str(path))
        elif path.suffix.lower() in [".xlsx", ".xls"]:
            text = parse_excel_file(str(path))
        else:
            return {"error": f"Unsupported file type: {path.suffix}"}
    except Exception as e:
        return {"error": f"Failed to parse document: {str(e)}"}
    
    # Extract fields using LLM
    try:
        extracted = extract_fields_from_text(text, fields)
        return {
            "success": True,
            "file": str(path),
            "fields": extracted
        }
    except Exception as e:
        return {"error": f"Failed to extract fields: {str(e)}"}


if __name__ == "__main__":
    # Script is called with injected variables from run_script tool
    # file_path and fields are injected by the Skill system
    
    if "file_path" not in locals():
        print("Error: file_path not provided")
        sys.exit(1)
    
    if "fields" not in locals():
        fields = ["company_name", "amount", "date", "document_type", "contact_person"]
    
    result = extract(file_path, fields)
    print(json.dumps(result, indent=2, ensure_ascii=False))
```

**Step 5: Commit**

```bash
git add skills/document_extractor/
git commit -m "feat: create Document Extractor Skill with SOP and scripts"
```

---

### Task 16: Create Export Script

**Files:**
- Create: `skills/document_extractor/scripts/export.py`
- Test: Manual testing

**Step 1: Create export script**

```python
# skills/document_extractor/scripts/export.py
"""
Export extraction results to Excel or JSON format.
"""
import json
from pathlib import Path
from datetime import datetime


def export_to_excel(data: dict, output_path: str) -> str:
    """Export extracted fields to Excel."""
    from openpyxl import Workbook
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Extraction Results"
    
    # Headers
    ws['A1'] = "Field"
    ws['B1'] = "Value"
    ws['C1'] = "Extracted At"
    
    # Data rows
    row = 2
    for field, value in data.get("fields", {}).items():
        ws[f'A{row}'] = field
        ws[f'B{row}'] = value if value else "N/A"
        ws[f'C{row}'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row += 1
    
    wb.save(output_path)
    return f"Exported to {output_path}"


def export_to_json(data: dict, output_path: str) -> str:
    """Export extracted fields to JSON."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    return f"Exported to {output_path}"


if __name__ == "__main__":
    # Injected variables:
    # - data: dict with extraction results
    # - format: "excel" or "json"
    # - output_path: where to save
    
    if "data" not in locals():
        print("Error: data not provided")
        sys.exit(1)
    
    if "format" not in locals():
        format = "json"
    
    if "output_path" not in locals():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"extraction_result_{timestamp}.{format}"
    
    if format == "excel":
        result = export_to_excel(data, output_path)
    else:
        result = export_to_json(data, output_path)
    
    print(result)
```

**Step 2: Update SKILL.md with export step**

```markdown
# Update Step 5 in SKILL.md

## Step 5: Offer Export Options

Ask the user if they want to export results as:
- Excel file
- JSON file

If Excel:
```
run_script("document_extractor", "scripts/export.py", {
    "data": <extraction results>,
    "format": "excel",
    "output_path": "results.xlsx"
})
```

If JSON:
```
run_script("document_extractor", "scripts/export.py", {
    "data": <extraction results>,
    "format": "json",
    "output_path": "results.json"
})
```
```

**Step 3: Commit**

```bash
git add skills/document_extractor/scripts/export.py
git commit -m "feat: add export script for Excel and JSON output"
```

---

## Phase 5: Testing and Optimization (1-2 days)

### Task 17: End-to-End Integration Test

**Files:**
- Create: `tests/integration/test_end_to_end.py`
- Test: `tests/integration/test_end_to_end.py`

**Step 1: Create sample documents for testing**

```bash
mkdir -p tests/fixtures
```

```python
# tests/fixtures/sample_docs.py
"""Create sample documents for testing."""
from pathlib import Path
from docx import Document
from openpyxl import Workbook


def create_sample_word():
    """Create a sample Word document."""
    doc = Document()
    doc.add_heading("Test Report", 0)
    doc.add_paragraph("Company Name: ABC Corporation")
    doc.add_paragraph("Amount: $100,000")
    doc.add_paragraph("Date: 2024-01-15")
    doc.add_paragraph("Contact: John Doe")
    
    path = Path(__file__).parent / "test_report.docx"
    doc.save(path)
    return path


def create_sample_excel():
    """Create a sample Excel file."""
    wb = Workbook()
    ws = wb.active
    ws['A1'] = "Company Name"
    ws['B1'] = "Amount"
    ws['C1'] = "Date"
    ws['A2'] = "XYZ Inc"
    ws['B2'] = "50000"
    ws['C2'] = "2024-02-20"
    
    path = Path(__file__).parent / "test_data.xlsx"
    wb.save(path)
    return path


if __name__ == "__main__":
    create_sample_word()
    create_sample_excel()
    print("Sample documents created")
```

**Step 2: Run fixture creation**

```bash
python tests/fixtures/sample_docs.py
```

Expected: Two sample files created in `tests/fixtures/`.

**Step 3: Write end-to-end test**

```python
# tests/integration/test_end_to_end.py
"""End-to-end integration tests."""
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


@pytest.fixture
def sample_word_doc():
    from tests.fixtures.sample_docs import create_sample_word
    return str(create_sample_word())


def test_health_check():
    """Test health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_list_skills():
    """Test skills listing."""
    response = client.get("/api/skills")
    assert response.status_code == 200
    data = response.json()
    assert "skills" in data


def test_load_document_extractor_skill():
    """Test loading document extractor skill."""
    response = client.get("/api/skills/document_extractor")
    assert response.status_code == 200
    data = response.json()
    assert "sop" in data
    assert "document_extractor" in data["sop"]


def test_chat_stream_basic():
    """Test basic chat streaming."""
    response = client.post(
        "/api/chat/stream",
        json={"message": "Hello"}
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
```

**Step 4: Run integration tests**

```bash
pytest tests/integration/test_end_to_end.py -v
```

Expected: All tests PASS.

**Step 5: Commit**

```bash
git add tests/fixtures/ tests/integration/test_end_to_end.py
git commit -m "test: add end-to-end integration tests"
```

---

### Task 18: Error Handling and Logging

**Files:**
- Modify: `graph/nodes.py`
- Modify: `tools/code_executors.py`
- Create: `utils/logger.py`

**Step 1: Create logger utility**

```python
# utils/logger.py
import logging
from pathlib import Path
from datetime import datetime


def setup_logger(name: str) -> logging.Logger:
    """Setup logger with file and console handlers."""
    
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Create logs directory
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # File handler
    log_file = logs_dir / f"{datetime.now().strftime('%Y-%m-%d')}.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # Formatter
    formatter = logging.Formatter(
        '[%(levelname)s] %(asctime)s - %(name)s - %(message)s'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


# Global logger
logger = setup_logger("agent_one")
```

**Step 2: Update nodes.py with error handling**

```python
# graph/nodes.py (add error handling)
from utils.logger import logger


def llm_node(state: AgentState) -> dict:
    """LLM Node with error handling."""
    try:
        logger.info("LLM Node: Processing message")
        llm = get_llm_with_tools()
        messages = state["messages"]
        
        response = llm.invoke(messages)
        
        logger.info(f"LLM Node: Generated response")
        
        return {
            "messages": [response]
        }
    
    except Exception as e:
        logger.error(f"LLM Node error: {str(e)}")
        from langchain_core.messages import AIMessage
        return {
            "messages": [
                AIMessage(content=f"Error: LLM service unavailable - {str(e)}")
            ]
        }


def tool_node(state: AgentState) -> dict:
    """Tool Node with error handling."""
    try:
        logger.info("Tool Node: Executing tool calls")
        # ... existing code ...
    
    except Exception as e:
        logger.error(f"Tool Node error: {str(e)}")
        from langchain_core.messages import ToolMessage
        return {
            "messages": [
                ToolMessage(
                    content=f"Tool execution error: {str(e)}",
                    tool_call_id="error"
                )
            ]
        }
```

**Step 3: Update code_executors.py with timeout and error handling**

```python
# tools/code_executors.py (update actually_execute_python)
from utils.logger import logger


def actually_execute_python(code: str, timeout: int = 60) -> str:
    """Execute Python code with error handling."""
    logger.info(f"Executing Python code (timeout: {timeout}s)")
    
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_file = f.name
        
        result = subprocess.run(
            ["python", temp_file],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.getcwd()
        )
        
        if result.returncode != 0:
            logger.error(f"Python execution error: {result.stderr}")
            return f"Error: {result.stderr}"
        
        logger.info("Python execution successful")
        return result.stdout or "Execution successful (no output)"
    
    except subprocess.TimeoutExpired:
        logger.error("Python execution timeout")
        return "Error: Execution timeout (60s)"
    except Exception as e:
        logger.error(f"Python execution error: {str(e)}")
        return f"Error: {str(e)}"
    finally:
        if 'temp_file' in locals():
            os.unlink(temp_file)
```

**Step 4: Write test for error handling**

```python
# tests/test_error_handling.py
from tools.code_executors import actually_execute_python


def test_execute_python_timeout():
    """Test that long-running code times out."""
    code = "import time; time.sleep(100)"
    result = actually_execute_python(code, timeout=2)
    assert "timeout" in result.lower()


def test_execute_python_syntax_error():
    """Test that syntax errors are caught."""
    code = "print(invalid syntax here"
    result = actually_execute_python(code)
    assert "Error" in result
```

**Step 5: Run tests**

```bash
pytest tests/test_error_handling.py -v
```

Expected: Tests PASS.

**Step 6: Commit**

```bash
git add utils/logger.py graph/nodes.py tools/code_executors.py tests/test_error_handling.py
git commit -m "feat: add error handling and logging"
```

---

### Task 19: Documentation

**Files:**
- Modify: `README.md`
- Create: `docs/QUICKSTART.md`

**Step 1: Update README.md**

```markdown
# 办公助手 Agent

基于 FastAPI 和 LangChain/LangGraph 的 LLM 网关，支持文档提取功能。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 到 `.env` 并填写你的 API Key:

```bash
copy .env.example .env
```

编辑 `.env`:
```
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_api_key_here
```

### 3. 启动服务

```bash
python main.py
```

服务将在 http://127.0.0.1:8000 启动。

### 4. 测试

```bash
curl http://localhost:8000/health
```

## API 接口

### 对话接口

```bash
curl -X POST http://localhost:8000/api/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}'
```

### Skill 管理

```bash
# 获取 Skill 列表
curl http://localhost:8000/api/skills

# 获取 Skill 详情
curl http://localhost:8000/api/skills/document_extractor
```

## 使用文档提取功能

1. 准备 Word 或 Excel 文件
2. 发送消息：「从 C:\path\to\file.docx 提取公司名称和金额」
3. 系统会提示确认代码执行
4. 确认后返回提取结果

## 开发文档

- [设计文档](docs/plans/2026-02-25-document-extractor-agent-design.md)
- [Skill 开发指南](skill_guide.md)
```

**Step 2: Create QUICKSTART.md**

```markdown
# Quick Start Guide

## Prerequisites

- Python 3.10+
- LLM API Key (DeepSeek, Qwen, etc.)

## Installation

1. **Clone and install:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure:**
   ```bash
   copy .env.example .env
   # Edit .env with your API key
   ```

3. **Run:**
   ```bash
   python main.py
   ```

## First Extraction

1. Open browser to http://localhost:8000/docs
2. Try `/health` endpoint
3. Call `/api/skills` to see available skills
4. Use `/api/chat/stream` with message:
   ```json
   {"message": "从 C:\\test.docx 提取公司名称"}
   ```

## Next Steps

- Read [design document](plans/2026-02-25-document-extractor-agent-design.md)
- Create your own Skill (see [skill_guide.md](../skill_guide.md))
```

**Step 3: Commit**

```bash
git add README.md docs/QUICKSTART.md
git commit -m "docs: add README and quick start guide"
```

---

## Task 20: Final Verification

**Step 1: Run all tests**

```bash
pytest tests/ -v --tb=short
```

Expected: All tests PASS.

**Step 2: Start server and verify endpoints**

```bash
python main.py
```

In another terminal:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/api/skills
```

Expected: Both return valid JSON responses.

**Step 3: Verify git status**

```bash
git log --oneline
```

Expected: 20+ commits showing incremental development.

**Step 4: Create final summary commit**

```bash
git add .
git commit -m "feat: MVP complete - document extractor agent ready"
```

---

## Summary

**Total Tasks:** 20  
**Estimated Time:** 8-12 working days  
**Final Deliverable:** Working MVP with document extraction capability

**Key Features:**
- ✅ FastAPI + LangGraph Agent framework
- ✅ SSE streaming chat API
- ✅ HITL code execution confirmation
- ✅ Skill system with loader
- ✅ Document Extractor Skill (Word/Excel)
- ✅ Multi-format export (Excel/JSON)
- ✅ Error handling and logging
- ✅ Comprehensive tests
