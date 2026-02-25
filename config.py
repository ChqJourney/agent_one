import json
from pathlib import Path
from typing import Dict
from pydantic import BaseModel


class LLMConfig(BaseModel):
    provider: str = "kimi"
    model: str = "moonshot-v1-128k"
    api_keys: Dict[str, str] = {}
    
    def get_api_key(self, provider: str) -> str:
        """Get API key for specified provider."""
        return self.api_keys.get(provider, "")


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000


class SkillsConfig(BaseModel):
    dir: str = "skills"


class LoggingConfig(BaseModel):
    debug: bool = False


class Settings(BaseModel):
    llm: LLMConfig
    server: ServerConfig
    skills: SkillsConfig
    logging: LoggingConfig = LoggingConfig()
    
    @classmethod
    def load(cls, config_path: str = "config.json") -> "Settings":
        """Load settings from JSON file."""
        path = Path(config_path)
        
        if not path.exists():
            raise FileNotFoundError(
                f"Configuration file not found: {path.absolute()}\n"
                f"Please copy config.json.example to {config_path} and configure it."
            )
        
        with open(path, "r", encoding="utf-8") as f:
            config_data = json.load(f)
        
        return cls(**config_data)
    
    @property
    def llm_provider(self) -> str:
        """Get LLM provider (for backward compatibility)."""
        return self.llm.provider
    
    @property
    def llm_model(self) -> str:
        """Get LLM model (for backward compatibility)."""
        return self.llm.model
    
    @property
    def deepseek_api_key(self) -> str:
        """Get DeepSeek API key (for backward compatibility)."""
        return self.llm.get_api_key("deepseek")
    
    @property
    def qwen_api_key(self) -> str:
        """Get Qwen API key (for backward compatibility)."""
        return self.llm.get_api_key("qwen")
    
    @property
    def kimi_api_key(self) -> str:
        """Get Kimi API key (for backward compatibility)."""
        return self.llm.get_api_key("kimi")
    
    @property
    def host(self) -> str:
        """Get server host (for backward compatibility)."""
        return self.server.host
    
    @property
    def port(self) -> int:
        """Get server port (for backward compatibility)."""
        return self.server.port
    
    @property
    def skills_dir(self) -> Path:
        """Get skills directory (for backward compatibility)."""
        return Path(self.skills.dir)
    
    @property
    def debug_mode(self) -> bool:
        """Get debug mode flag (for backward compatibility)."""
        return self.logging.debug


# Load settings from config.json
settings = Settings.load()
