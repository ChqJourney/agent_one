import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

_logger_instance: Optional[logging.Logger] = None


def setup_logger(name: str = "agent_one", debug_mode: bool = False) -> logging.Logger:
    """
    Setup logger with file and console handlers.
    
    Args:
        name: Logger name (default: "agent_one")
        debug_mode: Enable DEBUG level logging
        
    Returns:
        Configured logger instance
    """
    global _logger_instance
    
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG if debug_mode else logging.INFO)
    
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    log_file = logs_dir / f"{datetime.now().strftime('%Y-%m-%d')}.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG if debug_mode else logging.INFO)
    
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG if debug_mode else logging.INFO)
    
    formatter = logging.Formatter(
        '[%(levelname)s] %(asctime)s - %(name)s - %(message)s'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.handlers.clear()
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    _logger_instance = logger
    return logger


def get_logger(name: str = "agent_one", debug_mode: bool = False, add_file_handler: bool = False) -> logging.Logger:
    """
    Get logger instance.
    
    Args:
        name: Logger name (default: "agent_one")
        debug_mode: Enable DEBUG level (only used when creating new logger)
        add_file_handler: Also add file handler (default: False)
        
    Returns:
        Logger instance (returns setup logger if name matches, or creates basic one)
    """
    if _logger_instance is not None and name == "agent_one":
        return _logger_instance
    
    logger = logging.getLogger(name)
    if not logger.handlers:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.DEBUG if debug_mode else logging.INFO)
        console_handler.setFormatter(logging.Formatter(
            '[%(levelname)s] %(asctime)s - %(name)s - %(message)s'
        ))
        logger.addHandler(console_handler)
        logger.setLevel(logging.DEBUG if debug_mode else logging.INFO)
        
        if add_file_handler:
            logs_dir = Path("logs")
            logs_dir.mkdir(exist_ok=True)
            log_file = logs_dir / f"{datetime.now().strftime('%Y-%m-%d')}.log"
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG if debug_mode else logging.INFO)
            file_handler.setFormatter(logging.Formatter(
                '[%(levelname)s] %(asctime)s - %(name)s - %(message)s'
            ))
            logger.addHandler(file_handler)
    
    return logger


def log_ai_response(response: str | dict, model: str = "unknown", logger: logging.Logger | None = None) -> None:
    """
    Log AI model response at DEBUG level.
    
    Args:
        response: AI response content (string or dict with tool_calls)
        model: Model name/identifier
        logger: Logger instance (uses default logger if not provided)
    """
    log = logger or get_logger()
    
    if not log.isEnabledFor(logging.DEBUG):
        return
    
    if isinstance(response, dict):
        content = json.dumps(response, ensure_ascii=False)
    else:
        content = str(response)
    
    log.debug(f"[{model}] AI Response: {content}")
