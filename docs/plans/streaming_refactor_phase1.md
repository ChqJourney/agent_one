# Streaming API Refactor - 实施计划与风险评估

## 项目概况
将当前同步调用 (`agent_graph.invoke()`) 重构为异步流式传输 (`astream_events()`),实现真正的 Token 级 SSE 流式响应。

**当前状态:**
- LangGraph 版本: 1.0.9 ✅
- 当前实现: 同步 invoke,仅支持 `thinking` 和 `final` 两种事件
- 目标实现: 异步 astream_events,支持 `token`, `tool_start`, `tool_end`, `error` 等事件

**关键决策确认:**
1. ✅ **HITL 禁用**: MVP 阶段不包含代码执行确认流程
2. ✅ **双端点设计**: 单消息 `/stream` 和多消息 `/stream/multi`
3. ✅ **无持久化**: 会话状态内存管理(后期可添加 LangGraph checkpointer)
4. ✅ **手动测试**: 集成测试采用手工方式

---

## Phase 1: 核心异步基础设施

### Task 1.1: 使 llm_node 支持异步
**文件:** `graph/nodes.py`

**当前实现:**
```python
def llm_node(state: AgentState) -> dict:
    llm = get_llm_with_tools()
    messages = state["messages"]
    response = llm.invoke(messages)  # 同步调用
    return {"messages": [response]}
```

**目标实现:**
```python
async def llm_node(state: AgentState) -> dict:
    llm = get_llm_with_tools()
    messages = state["messages"]
    response = await llm.ainvoke(messages)  # 异步调用
    return {"messages": [response]}
```

**技术要点:**
- LangGraph 同时支持同步和异步节点
- 只需将函数改为 `async def` 并使用 `await llm.ainvoke()`
- 保持返回类型不变(`dict`)

**验证方式:**
```bash
.venv/Scripts/pytest tests/graph/test_llm_node.py -v
```

**预计工作量:** 30 分钟
**风险等级:** 🟢 低

---

### Task 1.2: 添加 Token 粒度测试
**文件:** `tests/graph/test_token_granularity.py` (新建)

**测试目标:**
验证 `on_chat_model_stream` 事件生成的 Token 粒度是否足够细,以提供良好的打字机效果。

**测试逻辑:**
```python
import pytest
from graph.agent_graph import agent_graph
from graph.state import AgentState
from langchain_core.messages import HumanMessage

@pytest.mark.asyncio
async def test_token_granularity():
    """Test that token events are sufficiently granular."""
    state = AgentState(
        messages=[HumanMessage(content="Count from 1 to 5")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    token_events = []
    async for event in agent_graph.astream_events(state, version="v2"):
        if event["event"] == "on_chat_model_stream":
            chunk = event["data"].get("chunk")
            if chunk and hasattr(chunk, "content"):
                token_events.append(chunk.content)
    
    # Assertions
    assert len(token_events) > 3, f"Expected more than 3 token events, got {len(token_events)}"
    
    # Check average token length (should be reasonably small)
    avg_length = sum(len(t) for t in token_events) / len(token_events)
    assert avg_length < 50, f"Average token length too large: {avg_length}"
```

**通过标准:**
- 生成超过 3 个 token 事件
- 平均 token 长度小于 50 个字符

**失败处理:**
如果粒度太粗,需要在客户端实现平滑处理(如打字机效果的动画延迟)。

**预计工作量:** 45 分钟
**风险等级:** 🟡 中(取决于 LLM Provider 的行为)

---

### Task 1.3: 更新 Graph 支持异步节点
**文件:** `graph/agent_graph.py`

**当前实现:**
```python
builder.add_node("llm", llm_node)  # 目前 llm_node 是同步的
```

**目标实现:**
```python
# 在 llm_node 改为 async def 后,LangGraph 会自动处理
# 无需修改 graph 定义代码,但需要验证
builder.add_node("llm", llm_node)  # 自动支持 async
```

**技术要点:**
- LangGraph 的 `StateGraph` 同时支持同步和异步节点
- 将 `llm_node` 改为 `async def` 后,使用 `await agent_graph.ainvoke()` 或 `agent_graph.astream_events()` 时会自动以异步方式调用
- `tool_node` 和 `code_executor_node` 可以保持同步(它们不涉及 LLM 调用)

**验证方式:**
```python
# 测试脚本
import asyncio
from graph.agent_graph import agent_graph
from graph.state import AgentState
from langchain_core.messages import HumanMessage

async def test_async_graph():
    state = AgentState(
        messages=[HumanMessage(content="Hello")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    # 使用 astream_events 验证异步流程
    events = []
    async for event in agent_graph.astream_events(state, version="v2"):
        events.append(event["event"])
    
    print(f"Events captured: {events}")
    assert "on_chain_start" in events
    assert "on_chain_end" in events

if __name__ == "__main__":
    asyncio.run(test_async_graph())
```

**预计工作量:** 30 分钟
**风险等级:** 🟢 低

---

## Phase 1 完成检查点

**交付物:**
1. ✅ `llm_node` 改为异步实现 (`graph/nodes.py`)
2. ✅ Token 粒度测试通过 (`tests/graph/test_token_granularity.py`)
3. ✅ Graph 验证支持异步节点 (`graph/agent_graph.py`)

**验证命令:**
```bash
# 运行所有 Phase 1 测试
.venv/Scripts/pytest tests/graph/test_llm_node.py tests/graph/test_token_granularity.py -v

# 验证异步 graph 工作正常
.venv/Scripts/python.exe -c "import asyncio; from graph.agent_graph import agent_graph; print('Async graph loaded successfully')"
```

**下一阶段准备:**
完成 Phase 1 后,继续 Phase 2: 创建 Streaming Generator 使用 astream_events。

---

**预计 Phase 1 总工作量:** 1.5-2 小时
**建议执行模式:** 所有 Task 1.1-1.3 可以并行开发,最后统一验证
