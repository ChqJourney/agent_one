from tools.code_executors import (
    execute_python,
    actually_execute_python,
    execute_shell,
    actually_execute_shell
)


def test_execute_python_returns_pending():
    result = execute_python.invoke({"code": "print('hello')"})
    assert result["status"] == "pending"
    assert result["type"] == "python"


def test_actually_execute_python():
    result = actually_execute_python("print('hello from python')")
    assert "hello from python" in result


def test_execute_shell_returns_pending():
    result = execute_shell.invoke({"command": "echo hello"})
    assert result["status"] == "pending"


def test_actually_execute_shell():
    result = actually_execute_shell("echo hello")
    assert "hello" in result
