from langchain_openai import ChatOpenAI
from config import settings


def get_llm():
    """Get LLM instance based on provider configuration."""
    
    if settings.llm_provider == "deepseek":
        return ChatOpenAI(
            openai_api_key=settings.deepseek_api_key,
            openai_api_base="https://api.deepseek.com/v1",
            model=settings.llm_model,
            temperature=0,
            streaming=True
        )
    elif settings.llm_provider == "qwen":
        return ChatOpenAI(
            openai_api_key=settings.qwen_api_key,
            openai_api_base="https://dashscope.aliyuncs.com/compatible-mode/v1",
            model=settings.llm_model,
            temperature=0,
            streaming=True
        )
    else:
        raise ValueError(f"Unknown provider: {settings.llm_provider}")
