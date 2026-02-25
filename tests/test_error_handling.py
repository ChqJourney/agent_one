from utils.logger import get_logger
from tools.code_executors import actually_execute_python

logger = get_logger("test_error_handling")


def test_execute_python_timeout():
    """Test that long-running code times out."""
    code = "import time; time.sleep(100)"
    result = actually_execute_python(code, timeout=2)
    assert "timeout" in result.lower()


def test_execute_python_syntax_error():
    """Test that syntax errors are caught."""
    code = "print(invalid syntax here"
    result = actually_execute_python(code)
    assert "Error" in result
