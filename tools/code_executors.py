from langchain_core.tools import tool
import subprocess
import tempfile
import os
from pathlib import Path


@tool
def execute_python(code: str, file_path: str | None = None) -> dict:
    """
    Execute Python code. Returns pending status for HITL confirmation.
    
    Args:
        code: Python code to execute
        file_path: Optional path to save code before execution
    """
    return {
        "status": "pending",
        "type": "python",
        "code": code,
        "file_path": file_path
    }


@tool
def execute_node(code: str) -> dict:
    """
    Execute Node.js code. Returns pending status for HITL confirmation.
    """
    return {
        "status": "pending",
        "type": "node",
        "code": code
    }


@tool
def execute_shell(command: str) -> dict:
    """
    Execute shell command. Returns pending status for HITL confirmation.
    
    Security: Dangerous commands will be flagged for critical-level confirmation.
    """
    dangerous_keywords = ["rm -rf", "del /f", "format", "rmdir /s"]
    is_dangerous = any(kw in command.lower() for kw in dangerous_keywords)
    
    return {
        "status": "pending",
        "type": "shell",
        "command": command,
        "is_dangerous": is_dangerous
    }


def actually_execute_python(code: str, timeout: int = 60) -> str:
    """Actually execute Python code (called after HITL confirmation)."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(code)
        temp_file = f.name
    
    try:
        result = subprocess.run(
            ["python", temp_file],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.getcwd()
        )
        
        if result.returncode != 0:
            return f"Error: {result.stderr}"
        
        return result.stdout or "Execution successful (no output)"
    
    except subprocess.TimeoutExpired:
        return "Error: Execution timeout"
    finally:
        os.unlink(temp_file)


def actually_execute_shell(command: str, timeout: int = 60) -> str:
    """Actually execute shell command (called after HITL confirmation)."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.getcwd()
        )
        
        if result.returncode != 0:
            return f"Error: {result.stderr}"
        
        return result.stdout or "Command executed successfully"
    
    except subprocess.TimeoutExpired:
        return "Error: Command timeout"
