# 办公助手 Agent - Document Extractor MVP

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

## 可用 Skills

- **document_extractor**: 从 Word/Excel 文档提取 predefined fields

## 运行测试

```bash
pytest tests/ -v
```

## 项目结构

```
.
├── api/              # FastAPI 路由
├── graph/            # LangGraph 状态机
├── tools/            # 工具函数
├── skills/           # Skills 目录
├── tests/            # 测试用例
└── utils/            # 工具函数
```

## 架构说明

- **FastAPI**: Web 框架
- **LangGraph**: 状态机编排
- **LangChain**: LLM 抽象层
- **HITL**: 代码执行前需要用户确认
