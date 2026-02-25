# Streaming API Refactor - 实施计划 (含 HITL MVP)

## 项目概况
将当前同步调用重构为异步流式传输,实现真正的 Token 级 SSE 流式响应,**包含 HITL (Human-in-the-Loop) 代码执行确认流程**。

**关键决策:**
- ✅ **方案 A**: 保守重构,分阶段实施
- ✅ **HITL 纳入 MVP**: 支持代码执行确认流程
- ✅ **LangGraph 1.0.9**: 支持 `astream_events` 和 HITL 模式
- ✅ **双端点设计**: 单消息 `/stream` 和多消息 `/stream/multi`
- ✅ **内存存储**: Pending confirmations 存储在内存中

---

## HITL 流式架构 (基于 LangGraph 推荐模式)

### 核心设计原则
根据 LangGraph 流式 HITL 最佳实践:
1. **流不中断**: 使用 `astream_events` 持续流式传输
2. **事件驱动**: 通过不同事件类型表示状态变化
3. **客户端主导**: 客户端决定何时发送确认请求

### 架构流程

```
┌──────────┐      SSE Stream      ┌──────────────┐
│  Client  │ ◀──────────────────  │    Server    │
└────┬─────┘                      └──────┬───────┘
     │                                   │
     │ ◀── event: token                  │ LLM generating
     │ ◀── event: token                │
     │ ◀── event: tool_start           │ Tool executing
     │ ◀── event: tool_end             │
     │ ◀── event: confirmation_needed  │ HITL required
     │                                   │
     │ ── POST /api/execute/confirm ──▶ │ User approves
     │                                   │
     │ ◀── event: token (SSE reconnect)│ Resume execution
     │ ◀── event: final                 │ Complete
```

### HITL 状态流转

```
Normal Flow                    HITL Flow
───────────                    ─────────
   │                              │
   ▼                              ▼
┌──────────┐              ┌──────────────┐
│  LLM     │              │     LLM      │
│  Node    │              │    Node      │
└────┬─────┘              └──────┬───────┘
     │                             │
     ▼                             ▼
┌──────────┐              ┌──────────────┐
│  Tool    │              │     Tool     │
│  Node    │              │    Node      │
│          │              │ (Code exec)  │
└────┬─────┘              └──────┬───────┘
     │                             │
     │                             ▼
     │                      ┌──────────────┐
     │                      │ confirmation │
     │                      │   needed     │
     │                      └──────┬───────┘
     │                             │
     │                             ▼
     │                      ┌──────────────┐
     │                      │  User        │
     │                      │  confirms    │
     │                      └──────┬───────┘
     │                             │
     │                             ▼
     │                      ┌──────────────┐
     └─────────────────────▶│ Code         │
                            │ Executor     │
                            └──────────────┘
```

---

## 详细实施计划

### Phase 1: 核心异步基础设施 (预估: 3.5 小时)

#### Task 1.1: 使 llm_node 支持异步
**文件:** `graph/nodes.py`
**改动:** 将 `llm_node` 改为 `async def`,使用 `await llm.ainvoke()`
**预计:** 30 分钟 | **风险:** 🟢 低

#### Task 1.2: 添加 Token 粒度测试
**文件:** `tests/graph/test_token_granularity.py` (新建)
**目标:** 验证 `on_chat_model_stream` 事件的 Token 粒度
**预计:** 45 分钟 | **风险:** 🟡 中

#### Task 1.3: 实现 HITL 状态管理
**文件:** `graph/nodes.py` (修改 `tool_node`)
**目标:** 当检测到代码执行工具时,返回 `pending_confirmation` 状态
**预计:** 60 分钟 | **风险:** 🟡 中

#### Task 1.4: 实现确认 API
**文件:** `api/execute.py` (修改)
**目标:** 创建 `POST /api/execute/confirm` 端点,管理内存中的 pending confirmations
**预计:** 45 分钟 | **风险:** 🟡 中

### Phase 2: 流式生成器与 HITL 集成 (预估: 4.5 小时)

#### Task 2.1: 实现 SSE 流式生成器 (含 HITL)
**文件:** `api/chat.py` (重写 `generate_stream`)
**目标:** 
- 使用 `astream_events` 实现真正的 Token 级流式
- 处理事件类型: `token`, `tool_start`, `tool_end`, `confirmation_needed`, `final`, `error`
- 当遇到 `confirmation_needed` 时,发送事件并结束流(客户端通过新请求恢复)
**预计:** 120 分钟 | **风险:** 🔴 高

#### Task 2.2: 错误处理与重连
**文件:** `api/chat.py` (增强错误处理)
**目标:**
- 网络错误: 指数退避重试(最多 3 次)
- LLM 错误: 返回 `error` 事件,优雅关闭流
- 客户端断开: 检测连接关闭,取消 LLM 生成
**预计:** 60 分钟 | **风险:** 🟡 中

#### Task 2.3: 实现多消息端点
**文件:** `api/chat.py` (创建新端点)
**目标:**
- 创建 `POST /api/chat/stream/multi`
- 支持 `messages` 数组参数(多轮对话历史)
- 消息验证(格式检查、去重、顺序验证)
**预计:** 75 分钟 | **风险:** 🟡 中

### Phase 3: 测试与验证 (预估: 3 小时)

#### Task 3.1: 创建 HITL 测试脚本
**文件:** `test_hitl_flow.py` (新建)
**目标:**
- 创建端到端 HITL 流程测试脚本
- 覆盖场景: 正常流式 → HITL 中断 → 确认 → 恢复流式
- 提供可视化输出,便于手动验证
**预计:** 90 分钟 | **风险:** 🟡 中

#### Task 3.2: 手动集成测试
**目标:**
- 启动开发服务器
- 使用测试脚本验证所有场景:
  - 正常对话流式
  - 工具调用流式
  - HITL 确认流程
  - 错误处理
  - 多轮对话
**预计:** 60 分钟 | **风险:** 🟢 低

#### Task 3.3: 文档更新
**文件:** `docs/streaming-events.md` (更新)
**目标:**
- 更新 SSE 事件类型文档
- 添加 HITL 流程说明
- 提供客户端集成示例
**预计:** 30 分钟 | **风险:** 🟢 低

---

## 实施时间线

| 天数 | 任务 | 预计时间 |
|------|------|----------|
| **第 1 天** | Phase 1: 核心异步基础设施 | 3.5 小时 |
| | - Task 1.1: llm_node 异步化 | 30m |
| | - Task 1.2: Token 粒度测试 | 45m |
| | - Task 1.3: HITL 状态管理 | 60m |
| | - Task 1.4: 确认 API | 45m |
| **第 2 天** | Phase 2: 流式生成器与 HITL | 4.5 小时 |
| | - Task 2.1: SSE 流式生成器 | 120m |
| | - Task 2.2: 错误处理与重连 | 60m |
| | - Task 2.3: 多消息端点 | 75m |
| **第 3 天** | Phase 3: 测试与验证 | 3 小时 |
| | - Task 3.1: HITL 测试脚本 | 90m |
| | - Task 3.2: 手动集成测试 | 60m |
| | - Task 3.3: 文档更新 | 30m |

**总计:** 11 小时 (3 天)

---

## 风险缓解策略

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| **LangGraph 1.0.9 不支持 astream_events** | 🔴 高 | 验证版本,如不支持则降级到 0.2.x 版本 |
| **Token 粒度过粗** | 🟡 中 | 实现客户端平滑处理(打字机效果延迟) |
| **HITL 状态丢失** | 🔴 高 | 实现内存存储 + 会话恢复机制 |
| **客户端重连失败** | 🟡 中 | 实现指数退避重试 + 优雅错误处理 |
| **多消息历史混乱** | 🟡 中 | 实现严格的消息验证和去重逻辑 |

---

## 实施检查清单

### 开始实施前
- [ ] 确认 LangGraph 版本为 1.0.9 或兼容版本
- [ ] 创建 feature 分支: `feature/streaming-api-refactor`
- [ ] 备份当前代码(main 分支)
- [ ] 确保测试环境可访问 LLM API

### Phase 1 完成后
- [ ] 所有单元测试通过
- [ ] Token 粒度测试通过
- [ ] HITL 状态管理测试通过
- [ ] 确认 API 测试通过
- [ ] 代码审查完成

### Phase 2 完成后
- [ ] SSE 流式生成器测试通过
- [ ] HITL 流中断/恢复测试通过
- [ ] 错误处理和重连测试通过
- [ ] 多消息端点测试通过
- [ ] 性能测试(延迟 < 500ms)

### Phase 3 完成后
- [ ] 端到端 HITL 流程测试通过
- [ ] 手动集成测试完成
- [ ] 文档更新完成
- [ ] README 更新完成
- [ ] 合并到 main 分支

---

## 下一步行动

**立即开始:**
1. ✅ 创建 feature 分支 `feature/streaming-api-refactor`
2. 🔄 开始 **Task 1.1**: 使 `llm_node` 支持异步

**接下来:**
3. Task 1.2: Token 粒度测试
4. Task 1.3: HITL 状态管理
5. Task 1.4: 确认 API

**需要确认:**
- LangGraph 版本是否确实是 1.0.9? (需要验证)
- 是否接受内存存储 HITL 状态?(服务重启会丢失)
- 是否需要并行开发多个 Task?(建议顺序执行)

---

**准备就绪! 可以立即开始实施。** 🚀
