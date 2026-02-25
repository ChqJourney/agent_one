from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # LLM Provider
    llm_provider: str = "kimi"
    llm_model: str = "kimi-k2.5"
    deepseek_api_key: str = ""
    qwen_api_key: str = ""
    volcano_api_key: str = ""
    kimi_api_key: str = "sk-0SHpvwnDzW83kxpqBbz6JquS6IepfZDdgvU7XaOUUl1MV8jQ"
    
    # Server
    host: str = "127.0.0.1"
    port: int = 8000
    
    # Skills
    skills_dir: Path = Path("skills")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
