from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # LLM Provider
    llm_provider: str = "deepseek"
    llm_model: str = "deepseek-chat"
    deepseek_api_key: str = ""
    qwen_api_key: str = ""
    volcano_api_key: str = ""
    
    # Server
    host: str = "127.0.0.1"
    port: int = 8000
    
    # Skills
    skills_dir: Path = Path("skills")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
