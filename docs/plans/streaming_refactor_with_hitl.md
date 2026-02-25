# Streaming API Refactor - 实施计划 (含 HITL)

## 项目概况
将当前同步调用重构为异步流式传输,实现真正的 Token 级 SSE 流式响应,**包含 HITL (Human-in-the-Loop) 代码执行确认流程**。

**关键决策:**
- ✅ **方案 A**: 保守重构,分阶段实施
- ✅ **HITL 纳入 MVP**: 支持代码执行确认流程
- ✅ **LangGraph 1.0.9**: 支持 `astream_events` 和 HITL 模式
- ✅ **双端点设计**: 单消息 `/stream` 和多消息 `/stream/multi`
- ✅ **手动测试**: 集成测试采用手工方式

---

## HITL 流式架构设计

基于 LangGraph HITL 流式模式实现:

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────┐
│   Client    │────▶│  /api/chat/stream │────▶│   Graph     │
└─────────────┘     └──────────────────┘     └──────┬──────┘
     ▲                                              │
     │                                              ▼
     │                                       ┌─────────────┐
     │                                       │  LLM Node   │
     │                                       └──────┬──────┘
     │                                              │
     │              ┌──────────────────┐             │
     └──────────────│ confirmation   │◀────────────┘
                    │ needed event    │
                    └──────────────────┘
                            │
                            ▼
                    ┌──────────────────┐
                    │ /api/execute/    │
                    │ confirm          │
                    └──────────────────┘
```

### HITL 交互流程

1. **正常流式**: Client ←→ Server SSE 流式传输 Token
2. **需要确认**: Server 发送 `confirmation_needed` 事件,流保持打开
3. **用户确认**: Client 通过新 HTTP 请求发送确认
4. **恢复流式**: Server 发送确认结果,继续 Token 流式传输

---

## Phase 1: 核心异步基础设施

### Task 1.1: 使 llm_node 支持异步
**文件:** `graph/nodes.py`

**目标实现:**
```python
async def llm_node(state: AgentState) -> dict:
    """LLM Node: Calls model with bound tools (async support)."""
    llm = get_llm_with_tools()
    messages = state["messages"]
    
    response = await llm.ainvoke(messages)
    
    return {"messages": [response]}
```

**预计工作量:** 30 分钟 | **风险:** 🟢 低

---

### Task 1.2: 添加 Token 粒度测试
**文件:** `tests/graph/test_token_granularity.py` (新建)

**测试逻辑:**
```python
@pytest.mark.asyncio
async def test_token_granularity():
    """Test that token events are sufficiently granular."""
    state = AgentState(
        messages=[HumanMessage(content="Count from 1 to 5")],
        active_skills=[], pending_confirmation=None, confirmation_result=None
    )
    
    token_events = []
    async for event in agent_graph.astream_events(state, version="v2"):
        if event["event"] == "on_chat_model_stream":
            chunk = event["data"].get("chunk")
            if chunk and hasattr(chunk, "content"):
                token_events.append(chunk.content)
    
    # Assertions
    assert len(token_events) > 3
    avg_length = sum(len(t) for t in token_events) / len(token_events)
    assert avg_length < 50
```

**预计工作量:** 45 分钟 | **风险:** 🟡 中

---

### Task 1.3: 实现 HITL 状态管理
**文件:** `graph/nodes.py` (修改 tool_node)

**HITL 流程实现:**
```python
def tool_node(state: AgentState) -> dict:
    """Tool Node: Executes tool calls with HITL support for code execution."""
    messages = state["messages"]
    last_message = messages[-1]
    
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
    
    results = []
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]
        
        # HITL: Code execution requires confirmation
        if tool_name in ["execute_python", "execute_node", "execute_shell"]:
            return {
                "pending_confirmation": {
                    "type": tool_name,
                    "args": tool_args,
                    "tool_call_id": tool_id
                }
            }
        
        # Execute builtin tools immediately
        if tool_name == "calculator":
            result = calculator.invoke(tool_args)
        elif tool_name == "get_current_time":
            result = get_current_time.invoke(tool_args)
        # ... other tools
        
        results.append(ToolMessage(content=str(result), tool_call_id=tool_id))
    
    return {"messages": results}
```

**预计工作量:** 60 分钟 | **风险:** 🟡 中

---

## Phase 2: 流式生成器与 HITL 集成

### Task 2.1: 实现 SSE 流式生成器 (含 HITL)
**文件:** `api/chat.py` (重写 generate_stream)

**目标实现:**
```python
async def generate_stream(
    message: str, 
    session_id: str | None = None,
    pending_confirmations: dict | None = None
) -> AsyncGenerator[str, None]:
    """Generate SSE stream with HITL support."""
    
    # Build state
    state = AgentState(
        messages=[HumanMessage(content=message)],
        active_skills=[],
        pending_confirmation=pending_confirmations,
        confirmation_result=None
    )
    
    yield f"event: thinking\ndata: {json.dumps({'content': 'Processing...'})}\n\n"
    
    try:
        async for event in agent_graph.astream_events(state, version="v2"):
            kind = event["event"]
            
            # Stream tokens
            if kind == "on_chat_model_stream":
                chunk = event["data"].get("chunk")
                if chunk and hasattr(chunk, "content"):
                    content = chunk.content
                    if content:
                        yield f"event: token\ndata: {json.dumps({'content': content})}\n\n"
            
            # Tool execution
            elif kind == "on_tool_start":
                tool_name = event.get("name", "unknown")
                yield f"event: tool_start\ndata: {json.dumps({'tool': tool_name})}\n\n"
            
            elif kind == "on_tool_end":
                tool_name = event.get("name", "unknown")
                output = event["data"].get("output", "")
                yield f"event: tool_end\ndata: {json.dumps({'tool': tool_name, 'output': str(output)})}\n\n"
            
            # HITL: Confirmation needed
            elif kind == "on_chain_end" and event.get("name") == "tool":
                output = event["data"].get("output", {})
                if isinstance(output, dict) and output.get("pending_confirmation"):
                    yield f"event: confirmation_needed\ndata: {json.dumps({\n                        'type': output['pending_confirmation']['type'],\n                        'args': output['pending_confirmation']['args'],\n                        'tool_call_id': output['pending_confirmation']['tool_call_id']\n                    })}\n\n"
                    
                    # Stream remains open, waiting for confirmation via separate HTTP request
                    return  # End current stream, client will reconnect after confirmation
            
            # Final response
            elif kind == "on_chain_end" and event.get("name") == "agent":
                # Extract final message from output
                pass
        
        # Send final event if not already sent
        yield f"event: final\ndata: {json.dumps({'content': 'Stream completed'})}\n\n"
        
    except Exception as e:
        yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"
```

**HITL 流程说明:**

1. **正常流式**: 持续发送 `token`, `tool_start`, `tool_end` 事件
2. **需要确认**: 发送 `confirmation_needed` 事件,流结束
3. **客户端操作**: 显示确认对话框,用户通过新 HTTP 请求 `POST /api/execute/confirm` 提交确认
4. **恢复流式**: 客户端重新连接 SSE,带上 `confirmation_result` 继续流程

**预计工作量:** 120 分钟 | **风险:** 🔴 高

---

### Task 2.2: 实现确认 API
**文件:** `api/execute.py` (修改)

**目标实现:**
```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import uuid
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
```

**关键设计:**

1. **内存存储**: `pending_confirmations` dict 存储待确认的执行请求
2. **确认流程**:
   - 当 `tool_node` 遇到代码执行工具时,将确认数据存入 `pending_confirmations`
   - 通过 SSE 发送 `confirmation_needed` 事件给客户端
   - 客户端调用 `POST /api/execute/confirm` 提交确认/拒绝
   - 服务端更新状态,客户端重新连接 SSE 继续执行
3. **会话管理**: 通过 `tool_call_id` 关联确认请求和原始工具调用

**预计工作量:** 90 分钟 | **风险:** 🟡 中

---

## Phase 3: 多轮对话与测试

### Task 3.1: 实现多消息端点
**文件:** `api/chat.py`

**目标实现:**
```python
@router.post("/stream/multi")
async def chat_stream_multi(payload: dict):
    """Stream chat response for multi-turn conversation using SSE."""
    messages = payload.get("messages", [])
    session_id = payload.get("session_id")
    confirmation_result = payload.get("confirmation_result")
    
    if not messages:
        raise HTTPException(status_code=400, detail="messages array is required")
    
    # Validate message format
    validated_messages = []
    for msg in messages:
        if not isinstance(msg, dict) or "role" not in msg or "content" not in msg:
            raise HTTPException(status_code=400, detail=f"Invalid message format: {msg}")
        
        if msg["role"] == "user":
            validated_messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            validated_messages.append(AIMessage(content=msg["content"]))
        elif msg["role"] == "tool":
            validated_messages.append(ToolMessage(content=msg["content"], tool_call_id=msg.get("tool_call_id", "")))
    
    # Check for duplicate messages by content hash
    message_hashes = [hash((m.type, m.content)) for m in validated_messages]
    if len(message_hashes) != len(set(message_hashes)):
        # Remove duplicates while preserving order
        seen = set()
        unique_messages = []
        for msg in validated_messages:
            h = hash((msg.type, msg.content))
            if h not in seen:
                seen.add(h)
                unique_messages.append(msg)
        validated_messages = unique_messages
    
    return StreamingResponse(
        generate_stream_multi(validated_messages, session_id, confirmation_result),
        media_type="text/event-stream"
    )


async def generate_stream_multi(
    messages: list, 
    session_id: str | None = None,
    confirmation_result: dict | None = None
) -> AsyncGenerator[str, None]:
    """Generate SSE stream for multi-turn conversation."""
    
    state = AgentState(
        messages=messages,
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=confirmation_result
    )
    
    yield f"event: thinking\ndata: {json.dumps({'content': 'Processing multi-turn conversation...'})}\n\n"
    
    # Same streaming logic as generate_stream...
    # (Reuse the event processing logic from Task 2.1)
```

**关键设计:**

1. **消息验证**: 检查每条消息的 `role` 和 `content` 字段
2. **去重机制**: 通过哈希检测并移除重复消息
3. **消息转换**: 将 JSON 格式转换为 LangChain Message 对象
4. **会话恢复**: 支持通过 `confirmation_result` 恢复中断的会话

**预计工作量:** 75 分钟 | **风险:** 🟡 中

---

### Task 3.2: 创建手动测试脚本
**文件:** `test_stream_hitl.py` (新建)

**测试脚本:**
```python
#!/usr/bin/env python3
"""Test streaming chat API with HITL (Human-in-the-Loop) support."""

import httpx
import asyncio
import json


async def test_stream_with_code_execution():
    """Test streaming with code execution that requires confirmation."""
    
    print("🧪 Testing HITL flow with code execution...")
    print("=" * 60)
    
    async with httpx.AsyncClient() as client:
        # Step 1: Start streaming with code execution request
        print("\n📤 Step 1: Sending request with code execution...")
        
        async with client.stream(
            "POST",
            "http://localhost:8000/api/chat/stream",
            json={"message": "Execute Python: print('Hello from HITL')"},
            timeout=60.0
        ) as response:
            response.raise_for_status()
            
            print("📥 Step 2: Receiving stream events...")
            print("-" * 60)
            
            confirmation_data = None
            
            async for line in response.aiter_lines():
                if line.startswith("event:"):
                    event_type = line.replace("event:", "").strip()
                    
                elif line.startswith("data:"):
                    data = json.loads(line.replace("data:", "").strip())
                    
                    if event_type == "token":
                        print(data["content"], end="", flush=True)
                    
                    elif event_type == "tool_start":
                        print(f"\n🔧 Tool started: {data['tool']}")
                    
                    elif event_type == "tool_end":
                        print(f"✅ Tool completed: {data['output']}")
                    
                    elif event_type == "confirmation_needed":
                        print(f"\n⚠️  CONFIRMATION REQUIRED!")
                        print(f"   Type: {data['type']}")
                        print(f"   Tool Call ID: {data['tool_call_id']}")
                        confirmation_data = data
                        break  # Exit stream to handle confirmation
            
            print("\n" + "=" * 60)
        
        # Step 3: Handle confirmation if needed
        if confirmation_data:
            print("\n📤 Step 3: Sending confirmation...")
            
            confirm_response = await client.post(
                "http://localhost:8000/api/execute/confirm",
                json={
                    "tool_call_id": confirmation_data["tool_call_id"],
                    "approved": True,  # Auto-approve for testing
                    "session_id": None
                }
            )
            
            print(f"✅ Confirmation response: {confirm_response.status_code}")
            print(f"📄 Response body: {confirm_response.text}")
            
            # Step 4: Resume stream with confirmation result
            print("\n📤 Step 4: Resuming stream with confirmation result...")
            
            async with client.stream(
                "POST",
                "http://localhost:8000/api/chat/stream",
                json={
                    "message": "Execute Python: print('Hello from HITL')",
                    "confirmation_result": {
                        "tool_call_id": confirmation_data["tool_call_id"],
                        "approved": True
                    }
                },
                timeout=60.0
            ) as response2:
                response2.raise_for_status()
                
                print("📥 Step 5: Receiving resumed stream...")
                print("-" * 60)
                
                async for line in response2.aiter_lines():
                    if line.startswith("event:"):
                        event_type = line.replace("event:", "").strip()
                    elif line.startswith("data:"):
                        data = json.loads(line.replace("data:", "").strip())
                        
                        if event_type == "token":
                            print(data["content"], end="", flush=True)
                        elif event_type == "final":
                            print(f"\n\n✅ Final: {data.get('content', '')}")
                        elif event_type == "error":
                            print(f"\n❌ Error: {data.get('error', '')}")
                
                print("\n" + "=" * 60)
    
    print("\n🎉 HITL test completed successfully!")


if __name__ == "__main__":
    asyncio.run(test_stream_with_code_execution())
```

**测试覆盖场景:**
1. ✅ 正常流式响应
2. ✅ 代码执行触发 HITL 确认
3. ✅ 用户确认流程
4. ✅ 确认后恢复流式传输
5. ✅ 错误处理

**预计工作量:** 90 分钟 | **风险:** 🟡 中

---

### Task 3.3: 文档更新/API 文档和事件类型说明

**文件:** `docs/api_reference.md` (新建)

#### API 端点完整说明

##### 1. `/api/chat/stream` - 单消息流式对话

**请求:**
```http
POST /api/chat/stream
Content-Type: application/json

{
    "message": "string (required)",
    "session_id": "string (optional)",
    "confirmation_result": {
        "tool_call_id": "string",
        "approved": "boolean"
    } (optional)
}
```

**响应:** `text/event-stream` (SSE)

**SSE 事件格式:**
```
event: <event_type>
data: <json_payload>
```

##### 2. `/api/chat/stream/multi` - 多消息流式对话

**请求:**
```http
POST /api/chat/stream/multi
Content-Type: application/json

{
    "messages": [
        {
            "role": "user|assistant|tool",
            "content": "string",
            "tool_call_id": "string (only for tool role)"
        }
    ],
    "session_id": "string (optional)",
    "confirmation_result": {
        "tool_call_id": "string",
        "approved": "boolean"
    } (optional)
}
```

**响应:** `text/event-stream` (SSE)

##### 3. `/api/execute/confirm` - HITL 确认端点

**请求:**
```http
POST /api/execute/confirm
Content-Type: application/json

{
    "tool_call_id": "string (required)",
    "approved": "boolean (required)",
    "session_id": "string (optional)"
}
```

**响应:**
```json
{
    "status": "approved|rejected",
    "message": "string"
}
```

##### 4. `/api/execute/pending` - 查询待确认列表 (调试用)

**请求:**
```http
GET /api/execute/pending
```

**响应:**
```json
{
    "pending_confirmations": {
        "<tool_call_id>": {
            "type": "execute_python|execute_node|execute_shell",
            "args": {}
        }
    }
}
```

---

#### SSE 事件类型完整说明

| 事件类型 | 触发时机 | 数据格式 | 客户端行为 |
|---------|---------|---------|-----------|
| `thinking` | 流开始,LLM 思考中 | `{"content": "Processing..."}` | 显示加载状态 |
| `token` | LLM 输出 Token | `{"content": "text"}` | 追加显示到响应区 |
| `tool_start` | 工具开始执行 | `{"tool": "tool_name"}` | 显示工具执行提示 |
| `tool_end` | 工具执行完成 | `{"tool": "tool_name", "output": "result"}` | 显示工具输出 |
| `confirmation_needed` | 需要用户确认 (HITL) | `{"type": "tool_name", "args": {}, "tool_call_id": "id"}` | 暂停流，显示确认对话框 |
| `final` | 流结束 | `{"content": "final_message"}` | 完成响应 |
| `error` | 发生错误 | `{"error": "error_message"}` | 显示错误信息 |
| `retry` | 重试中 | `{"attempt": 1, "wait_seconds": 2}` | 显示重试状态 |

---

#### 事件示例

**1. thinking 事件**
```json
{
    "content": "Processing your request..."
}
```

**2. token 事件**
```json
{
    "content": "Hello"
}
```

**3. tool_start 事件**
```json
{
    "tool": "execute_python"
}
```

**4. tool_end 事件**
```json
{
    "tool": "execute_python",
    "output": "Hello from HITL"
}
```

**5. confirmation_needed 事件**
```json
{
    "type": "execute_python",
    "args": {
        "code": "print('Hello from HITL')"
    },
    "tool_call_id": "call_abc123"
}
```

**6. final 事件**
```json
{
    "content": "The code has been executed successfully."
}
```

**7. error 事件**
```json
{
    "error": "Network timeout after 3 retries"
}
```

---

#### HITL 完整流程图

```
┌──────────┐                              ┌──────────┐
│  Client  │                              │  Server  │
└────┬─────┘                              └────┬─────┘
     │                                         │
     │  POST /api/chat/stream                  │
     │  {message: "Execute Python: ..."}       │
     ├────────────────────────────────────────>│
     │                                         │
     │  SSE: event: thinking                   │
     │<────────────────────────────────────────┤
     │                                         │
     │  SSE: event: token (multiple times)     │
     │<────────────────────────────────────────┤
     │                                         │
     │  SSE: event: tool_start                 │
     │<────────────────────────────────────────┤
     │                                         │
     │  SSE: event: confirmation_needed ⚠️     │
     │<────────────────────────────────────────┤
     │  (Stream ends)                          │
     │                                         │
     │  [User sees confirmation dialog]        │
     │                                         │
     │  POST /api/execute/confirm              │
     │  {tool_call_id: "...", approved: true}  │
     ├────────────────────────────────────────>│
     │                                         │
     │  Response: {status: "approved"}         │
     │<────────────────────────────────────────┤
     │                                         │
     │  POST /api/chat/stream (reconnect)      │
     │  {message: "...", confirmation_result:..}
     ├────────────────────────────────────────>│
     │                                         │
     │  SSE: event: token (resume)             │
     │<────────────────────────────────────────┤
     │                                         │
     │  SSE: event: final                      │
     │<────────────────────────────────────────┤
     │                                         │
```

---

#### 错误码说明

| HTTP 状态码 | 含义 | 处理方式 |
|-----------|------|---------|
| 200 | 成功 | 正常处理 SSE 流 |
| 400 | 请求参数错误 | 检查消息格式 |
| 404 | 确认请求不存在 | tool_call_id 无效或已过期 |
| 500 | 服务器内部错误 | 联系服务端排查 |

---

#### LLM 提供商配置

**支持以下 LLM 提供商:**

| 提供商 | 配置项 | 说明 |
|-------|-------|------|
| `deepseek` | `DEEPSEEK_API_KEY` | DeepSeek V3/V2 |
| `qwen` | `QWEN_API_KEY` | 通义千问 (DashScope) |
| `kimi` | `KIMI_API_KEY` | 月之暗面 (Moonshot) |

**环境变量示例 (.env):**
```env
LLM_PROVIDER=kimi
KIMI_API_KEY=your_kimi_api_key
LLM_MODEL=moonshot-v1-128k
```

**注意:** Kimi 模型使用 `MoonshotChat` 接口而非标准 `ChatOpenAI` 接口。

**预计工作量:** 30 分钟 | **风险:** 🟢 低

---

## 实施计划总览

| Phase | Task | 描述 | 工作量 | 风险 |
|-------|------|------|--------|------|
| **Phase 1** | 核心异步基础设施 | | **3 小时** | |
| 1.1 | llm_node 异步化 | 添加 `async`/`await` 支持 | 30m | 🟢 低 |
| 1.2 | Token 粒度测试 | 验证流式粒度 | 45m | 🟡 中 |
| 1.3 | HITL 状态管理 | 实现 tool_node HITL 支持 | 60m | 🟡 中 |
| 1.4 | 确认 API | 创建确认端点 | 45m | 🟡 中 |
| **Phase 2** | 流式生成器与 HITL | | **4 小时** | |
| 2.1 | SSE 流式生成器 | 含 HITL 事件处理 | 120m | 🔴 高 |
| 2.2 | 错误处理与重连 | 实现重试和优雅降级 | 60m | 🟡 中 |
| 2.3 | 多消息端点 | 支持对话历史 | 75m | 🟡 中 |
| **Phase 3** | 测试与验证 | | **3 小时** | |
| 3.1 | HITL 测试脚本 | 端到端 HITL 流程测试 | 90m | 🟡 中 |
| 3.2 | 手动集成测试 | 验证所有场景 | 60m | 🟢 低 |
| 3.3 | 文档更新 | API 文档和事件类型说明 | 30m | 🟢 低 |

**总计预计工作量:** 10 小时
**建议实施周期:** 3-4 天(含测试和调试)

---

## HITL 关键设计决策

### 1. **会话状态管理**

**方案:** 内存存储 + 会话 ID
```python
# 内存存储
pending_confirmations: Dict[str, dict] = {}

# 键: tool_call_id, 值: 确认数据
{
    "tool_call_id": {
        "type": "execute_python",
        "args": {"code": "print('hello')"},
        "session_id": "sess_123"
    }
}
```

**优势:**
- 简单快速,无需外部存储
- 适合 MVP 阶段

**局限:**
- 服务重启后丢失
- 不支持横向扩展

**未来改进:**
- 使用 LangGraph checkpointer 持久化
- Redis 等外部存储

### 2. **流中断与恢复机制**

**正常流程:**
```
Client ──SSE──▶ Server (持续发送 token)
                ▼
            需要确认
                ▼
Server ──SSE──▶ Client (confirmation_needed)
                ▼
            流结束 (client reconnects)
```

**确认后恢复:**
```
Client ──HTTP──▶ Server (POST /api/execute/confirm)
                 ▼
            确认处理
                 ▼
Client ◀──SSE── Server (新的流,带 confirmation_result)
                 ▼
            继续执行
```

**关键实现:**
```python
# 客户端重新连接时带上确认结果
{
    "message": "Execute Python: print('hello')",
    "confirmation_result": {
        "tool_call_id": "call_abc123",
        "approved": True
    }
}
```

### 3. **错误处理策略**

**错误分类:**

| 错误类型 | 处理方式 | 客户端行为 |
|---------|---------|-----------|
| **网络错误** | 3次指数退避重试 | 自动重连 |
| **LLM 错误** | 返回 error 事件,关闭流 | 显示错误信息 |
| **确认超时** | 返回 timeout 事件 | 提示用户重试 |
| **客户端断开** | 检测连接关闭,取消 LLM | 无 |

**实现示例:**
```python
async def generate_stream(...):
    retry_count = 0
    max_retries = 3
    
    while retry_count < max_retries:
        try:
            async for event in agent_graph.astream_events(state, version="v2"):
                # ... 处理事件
                pass
            break  # 成功,退出重试循环
            
        except httpx.NetworkError as e:
            retry_count += 1
            if retry_count >= max_retries:
                yield f"event: error\ndata: {json.dumps({'error': f'Network error after {max_retries} retries: {str(e)}'})}\n\n"
                return
            
            wait_time = 2 ** retry_count  # 指数退避
            yield f"event: retry\ndata: {json.dumps({'attempt': retry_count, 'wait_seconds': wait_time})}\n\n"
            await asyncio.sleep(wait_time)
            
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"
            return
```

---

## 下一步行动

根据更新后的计划,建议按以下顺序执行:

### 立即开始 (今天)
1. **Task 1.1**: 使 `llm_node` 支持异步
2. **Task 1.3**: 实现 HITL 状态管理

### 明天
3. **Task 1.2**: Token 粒度测试
4. **Task 1.4**: 实现确认 API
5. **Task 2.1**: SSE 流式生成器 (含 HITL)

### 后天
6. **Task 2.2**: 错误处理与重连
7. **Task 2.3**: 多消息端点
8. **Task 3.1**: HITL 测试脚本

### 验证与文档
9. **Task 3.2**: 手动集成测试
10. **Task 3.3**: 文档更新

---

**确认:** 
这个更新后的计划是否满足你的需求?我特别关注以下几点:

1. **HITL 实现方案**: 流中断→确认→恢复流的方式是否符合你的预期?
2. **会话管理**: 内存存储方案是否足够,还是需要立即引入持久化?
3. **实施优先级**: Phase 1-3 的顺序是否需要调整?

确认后我可以开始生成具体的代码实现。
