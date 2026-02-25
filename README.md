# 办公助手 Agent - Document Extractor MVP

基于 FastAPI 和 LangChain/LangGraph 的 LLM 网关，支持文档提取功能和 HITL 流式 API。

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 config.json

复制配置模板:
```bash
copy config.json.example config.json
```

编辑 `config.json`:
```json
{
    "llm": {
        "provider": "kimi",
        "model": "moonshot-v1-128k",
        "api_keys": {
            "deepseek": "your_deepseek_api_key",
            "qwen": "your_qwen_api_key",
            "kimi": "your_kimi_api_key"
        }
    },
    "server": {
        "host": "127.0.0.1",
        "port": 8000
    }
}
```

**支持的 LLM 提供商:**
- `kimi`: 月之暗面 (使用 `MoonshotChat` 接口)
- `deepseek`: DeepSeek V3/V2
- `qwen`: 通义千问 (DashScope)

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

### 流式对话接口 (SSE)

**单消息对话:**
```bash
curl -X POST http://localhost:8000/api/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}'
```

**多轮对话:**
```bash
curl -X POST http://localhost:8000/api/chat/stream/multi \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Hello"}]}'
```

### HITL 确认端点

**确认/拒绝代码执行:**
```bash
curl -X POST http://localhost:8000/api/execute/confirm \
  -H "Content-Type: application/json" \
  -d '{"tool_call_id": "call_abc123", "approved": true}'
```

**查询待确认列表:**
```bash
curl http://localhost:8000/api/execute/pending
```

### Skill 管理

```bash
# 获取 Skill 列表
curl http://localhost:8000/api/skills

# 获取 Skill 详情
curl http://localhost:8000/api/skills/document_extractor
```

## SSE 事件类型

| 事件类型 | 说明 | 数据格式 |
|---------|------|---------|
| `thinking` | LLM 思考中 | `{"content": "Processing..."}` |
| `token` | Token 输出 | `{"content": "text"}` |
| `tool_start` | 工具开始执行 | `{"tool": "tool_name"}` |
| `tool_end` | 工具执行完成 | `{"tool": "tool_name", "output": "result"}` |
| `confirmation_needed` | 需要用户确认 (HITL) | `{"type": "tool_name", "args": {}, "tool_call_id": "id"}` |
| `final` | 流结束 | `{"content": "final_message"}` |
| `error` | 发生错误 | `{"error": "error_message"}` |

## 使用文档提取功能

1. 准备 Word 或 Excel 文件
2. 发送消息：「从 C:\path\to\file.docx 提取公司名称和金额」
3. 系统会提示确认代码执行 (HITL)
4. 确认后返回提取结果

## 可用 Skills

- **document_extractor**: 从 Word/Excel 文档提取 predefined fields

## 运行测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行单个测试文件
pytest tests/api/test_chat.py -v

# 运行单个测试函数
pytest tests/api/test_chat.py::test_normal_streaming -v

# 运行 HITL 端到端测试 (需先启动服务)
python test_hitl_flow.py
```

## 项目结构

```
.
├── api/              # FastAPI 路由
│   ├── chat.py      # 对话端点
│   ├── execute.py   # HITL 确认端点
│   └── skills.py    # Skill 管理
├── graph/            # LangGraph 状态机
│   ├── state.py     # AgentState 定义
│   ├── agent_graph.py
│   └── nodes.py     # Node 实现
├── tools/            # 工具函数
│   ├── builtin_tools.py
│   └── code_executors.py
├── skills/           # Skills 目录
├── tests/            # 测试用例
├── utils/            # 工具函数
├── main.py           # 应用入口
├── config.py         # 配置管理
└── test_hitl_flow.py # HITL 测试脚本
```

## 架构说明

- **FastAPI**: Web 框架
- **LangGraph**: 状态机编排 (支持 `astream_events` 和 HITL)
- **LangChain**: LLM 抽象层
- **HITL**: 代码执行前使用 `interrupt()` 暂停等待用户确认

## 开发指南

详见 [AGENTS.md](AGENTS.md) 获取完整的开发规范和代码风格指南。

## 参考资料

- [LangGraph HITL 文档](https://langchain-ai.github.io/langgraph/how-tos/human_in_the_loop/)
- [FastAPI 流式响应](https://fastapi.tiangolo.com/advanced/server-sent-events/)
- [项目计划文档](docs/plans/streaming_refactor_with_hitl.md)
