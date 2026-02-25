from langchain_openai import ChatOpenAI
from config import settings
from langchain_community.chat_models.moonshot import MoonshotChat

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
            temperature=1,
            streaming=True
        )
    elif settings.llm_provider == "kimi":
        return ChatOpenAI(
            moonshot_api_key=settings.kimi_api_key,
            model=settings.llm_model,
            temperature=1,
            streaming=True,
            extra_body={"thinking": {"type": "enabled"}}  # 禁用 Kimi 的 thinking
        )
    else:
        raise ValueError(f"Unknown provider: {settings.llm_provider}")
