from langchain_openai import ChatOpenAI
from langchain_deepseek import ChatDeepSeek
from langchain_community.chat_models.moonshot import MoonshotChat
from config import settings


def get_llm():
    """Get LLM instance based on provider configuration."""
    
    if settings.llm_provider == "deepseek":
        return ChatDeepSeek(
            api_base="https://api.deepseek.com/v1",
            model=settings.llm_model,
            api_key=settings.deepseek_api_key,
            streaming=True,
        )
    elif settings.llm_provider == "qwen":
        return ChatOpenAI(
            api_key=settings.qwen_api_key,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            model=settings.llm_model,
            streaming=True,
        )
    elif settings.llm_provider == "kimi":
        return MoonshotChat(
            api_key=settings.kimi_api_key,
            base_url="https://api.moonshot.cn/v1",
            model=settings.llm_model,
            streaming=True,
        )
    else:
        raise ValueError(f"Unknown provider: {settings.llm_provider}")
