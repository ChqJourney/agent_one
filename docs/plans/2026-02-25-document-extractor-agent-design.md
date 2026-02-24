# Document Extractor Agent 设计文档

**创建日期**: 2026-02-25  
**版本**: v1.0  
**状态**: 已批准

---

## 一、项目概述

### 目标

构建一个基于 FastAPI 和 LangGraph 的 Agent 框架，支持通过 Skill 系统从本地 Word/Excel 文件中提取预定义字段，并提供多格式输出能力。

### MVP 核心功能

- 从本地 Word/Excel 文件中提取预定义字段
- 支持 Excel/JSON 多种输出格式
- 基于 LangGraph 的状态机框架
- Skill 系统（加载 + 执行）
- HITL（Human-in-the-Loop）代码执行确认机制

---

## 二、整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Application                      │
├─────────────────────────────────────────────────────────────┤
│  API Routes                                                  │
│  ├── /api/chat/stream  (SSE 流式对话)                         │
│  ├── /api/execute/confirm (代码执行确认)                      │
│  ├── /api/skills/*     (Skill 管理)                          │
│  └── /health           (健康检查)                            │
├─────────────────────────────────────────────────────────────┤
│  LangGraph Agent                                             │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────┐  │
│  │ LLM Node    │ →  │ Tool Node   │ →  │ Code Executor   │  │
│  │ (模型调用)   │ ←  │ (工具执行)  │    │ (HITL 确认)       │  │
│  └─────────────┘    └─────────────┘    └─────────────────┘  │
├─────────────────────────────────────────────────────────────┤
│  Tools Layer                                                 │
│  ├── system_tools (load_skill, read_resource, run_script)   │
│  └── code_executors (execute_python, execute_node,          │
│                      execute_shell)                          │
├─────────────────────────────────────────────────────────────┤
│  Skills Directory                                            │
│  └── document_extractor/                                     │
│      ├── SKILL.md                                            │
│      └── scripts/extract.py                                  │
└─────────────────────────────────────────────────────────────┘
```

### 核心流程

1. 用户发送消息：「从 `C:\reports\report1.docx` 提取公司名称和金额」
2. LLM Node 决定调用 Skill → Tool Node 执行 `load_skill("document_extractor")`
3. AI 按 SOP 调用 `run_script` → Code Executor 等待用户确认
4. 用户确认后 → 执行 `scripts/extract.py` → 直接读取本地文件 → 返回提取结果
5. 结果流式返回给用户

---

## 三、核心组件设计

### 1. LangGraph 状态定义

```python
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    active_skills: list[str]           # 当前激活的 Skill 列表
    pending_confirmation: dict | None  # 待确认的代码执行请求
    confirmation_result: dict | None   # 用户确认结果
```

### 2. 节点设计

| 节点 | 职责 | 关键逻辑 |
|------|------|----------|
| **LLM Node** | 调用模型，绑定工具 | 绑定所有 system_tools + 代码执行工具 |
| **Tool Node** | 执行工具调用 | 普通工具立即执行；代码执行工具返回 `pending_confirmation` |
| **Code Executor** | 处理 HITL 确认 | 检查 `pending_confirmation`，等待用户确认后执行 |

### 3. 代码执行工具

```python
# tools/code_executors.py

@tool
def execute_python(code: str, file_path: str | None = None) -> str:
    """执行 Python 代码（需要用户确认）"""
    return {"status": "pending", "type": "python", "code": code}

@tool
def execute_node(code: str) -> str:
    """执行 Node.js 代码（需要用户确认）"""
    return {"status": "pending", "type": "node", "code": code}

@tool
def execute_shell(command: str) -> str:
    """执行 Shell 命令（需要用户确认）"""
    return {"status": "pending", "type": "shell", "command": command}
```

### 4. Skill 加载机制

```python
# tools/system_tools.py

@tool
def load_skill(skill_name: str) -> str:
    """加载指定 Skill 的完整 SOP"""
    skill_path = SKILLS_DIR / skill_name / "SKILL.md"
    return sop_content

@tool
def read_resource(skill_name: str, resource_path: str) -> str:
    """读取 Skill 的参考文档"""
    return (SKILLS_DIR / skill_name / resource_path).read_text()

@tool
def run_script(skill_name: str, script_name: str, args: dict) -> str:
    """执行 Skill 脚本（需要用户确认）"""
    return {"status": "pending", "script": script_name, "args": args}
```

---

## 四、数据流和接口设计

### 1. 流式对话接口（SSE）

```
POST /api/chat/stream
Content-Type: application/json

{
    "message": "从 C:\\reports\\report1.docx 提取公司名称和金额",
    "session_id": "optional-session-id"
}
```

**响应流格式**：

```
event: thinking
data: {"content": "正在加载文档提取技能..."}

event: tool_call
data: {"name": "load_skill", "args": {"skill_name": "document_extractor"}}

event: pending_confirmation
data: {"confirmation_id": "xxx", "type": "python", "preview": "extract.py..."}

event: confirmation_approved
data: {"status": "executing..."}

event: final
data: {"content": "提取结果：公司名称=ABC 公司，金额=100 万", "output_format": "json"}
```

### 2. 代码执行确认接口

```
POST /api/execute/confirm
Content-Type: application/json

{
    "confirmation_id": "xxx",
    "approved": true,
    "session_id": "session-123"
}
```

### 3. Skill 管理接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/skills` | GET | 获取 Skill 列表 |
| `/api/skills/{name}` | GET | 获取 Skill 详情 |
| `/api/skills/refresh-all` | POST | 重新扫描 skills 目录 |

### 4. 时序图

```
用户 → FastAPI → LangGraph → LLM → Tool Node → Skill 脚本 → 本地文件
 ↑                                                                |
 |────────────────────── SSE 流式返回 ←─────────────────────────────┘
```

---

## 五、错误处理和安全设计

### 1. 错误处理策略

| 错误类型 | 处理方式 | 用户提示 |
|----------|----------|----------|
| **文件不存在** | 脚本执行失败，捕获异常 | 「文件路径不存在，请检查」 |
| **文件格式错误** | 解析异常，返回错误详情 | 「文件格式无法识别」 |
| **代码执行超时** | 设置 timeout（默认 60s） | 「代码执行超时」 |
| **LLM 调用失败** | 重试机制（最多 3 次） | 「模型服务暂时不可用」 |
| **Skill 加载失败** | 返回友好的 Skill 不存在提示 | 「技能不存在」 |

### 2. 安全设计

| 风险点 | 防护措施 |
|--------|----------|
| **任意代码执行** | HITL 确认机制 |
| **危险命令** | Shell 命令关键词检测 |
| **文件访问越界** | 限制脚本访问范围 |
| **无限循环** | 超时限制 + 最大迭代次数 |
| **API Key 泄露** | 环境变量存储 |

### 3. 日志记录

```
[INFO] User message received
[INFO] Tool call: load_skill(document_extractor)
[INFO] Tool call: run_script(extract.py) - pending confirmation
[INFO] User confirmed execution
[INFO] Script executed successfully
[ERROR] File not found
```

---

## 六、MVP 开发计划

### 阶段划分

| 阶段 | 目标 | 工期 | 交付物 |
|------|------|------|--------|
| **Phase 0** | 项目脚手架 | 0.5 天 | 基础目录结构、依赖配置 |
| **Phase 1** | 核心框架 | 2-3 天 | FastAPI + LangGraph 跑通 |
| **Phase 2** | 代码执行工具 | 1-2 天 | Python/Node/Shell 执行 + HITL |
| **Phase 3** | Skill 系统 | 1-2 天 | Skill 加载机制 + 示例 |
| **Phase 4** | 文档提取 Skill | 2-3 天 | Word/Excel 解析 + 字段提取 |
| **Phase 5** | 测试和优化 | 1-2 天 | 端到端测试、错误处理 |

### Phase 0: 项目脚手架

- [ ] 创建目录结构
- [ ] 编写 `requirements.txt`
- [ ] 配置 `.env.example`

### Phase 1: 核心框架

- [ ] `graph/state.py` - AgentState 定义
- [ ] `graph/nodes.py` - LLM Node、Tool Node
- [ ] `graph/agent_graph.py` - LangGraph 状态机
- [ ] `api/chat.py` - SSE 接口
- [ ] `main.py` - FastAPI 入口

### Phase 2: 代码执行工具

- [ ] `tools/code_executors.py` - 执行工具
- [ ] `graph/nodes.py` - Code Executor Node
- [ ] `api/execute.py` - 确认接口

### Phase 3: Skill 系统

- [ ] `tools/system_tools.py` - 系统工具
- [ ] `skills/loader.py` - Skill 加载器
- [ ] `api/skills.py` - Skill 接口

### Phase 4: 文档提取 Skill

- [ ] `skills/document_extractor/SKILL.md` - SOP
- [ ] `skills/document_extractor/scripts/extract.py` - 提取脚本
- [ ] `tools/document_parser.py` - 解析器
- [ ] 输出格式支持（Excel/JSON）

### Phase 5: 测试和优化

- [ ] 端到端测试
- [ ] 错误处理完善
- [ ] 日志记录
- [ ] 文档更新

---

## 七、技术栈

| 组件 | 技术选型 |
|------|----------|
| Web 框架 | FastAPI |
| Agent 框架 | LangGraph |
| LLM 调用 | LangChain |
| Word 解析 | python-docx |
| Excel 解析 | openpyxl |
| 流式传输 | SSE (Server-Sent Events) |

---

## 八、验收标准

### MVP 验收标准

- ✅ 服务启动后 `/health` 正常
- ✅ `/api/chat/stream` 支持流式对话
- ✅ 能调用 `load_skill` 加载 SOP
- ✅ 能调用 `run_script` 触发代码执行
- ✅ 用户确认后执行 Python 脚本
- ✅ 从 Word/Excel 提取预定义字段
- ✅ 支持 Excel 和 JSON 两种输出格式

---

## 附录：项目目录结构

```
agent_one/
├── main.py
├── config.py
├── requirements.txt
├── .env
├── .env.example
├── graph/
│   ├── state.py
│   ├── nodes.py
│   └── agent_graph.py
├── api/
│   ├── chat.py
│   ├── execute.py
│   └── skills.py
├── tools/
│   ├── code_executors.py
│   ├── system_tools.py
│   └── document_parser.py
├── skills/
│   └── document_extractor/
│       ├── SKILL.md
│       └── scripts/
│           └── extract.py
├── logs/
└── docs/
    └── plans/
```
