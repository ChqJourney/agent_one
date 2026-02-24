# Quick Start Guide

## Prerequisites

- Python 3.10+
- LLM API Key (DeepSeek, Qwen, etc.)

## Installation

1. **Install dependencies:**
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

- Read [design document](../docs/plans/2026-02-25-document-extractor-agent-design.md)
- Create your own Skill (see [skill_guide.md](../../skill_guide.md))
