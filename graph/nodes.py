from typing import TypedDict
from graph.state import AgentState
from graph.llm import get_llm
from tools.builtin_tools import calculator, get_current_time, get_current_date
from tools.code_executors import (
    execute_python,
    execute_node,
    execute_shell,
    actually_execute_python,
    actually_execute_shell
)
from tools.system_tools import load_skill, read_resource, run_script
from langchain_core.messages import ToolMessage


def get_llm_with_tools():
    """Get LLM instance with tools bound."""
    llm = get_llm()
    tools = [
        calculator,
        get_current_time,
        get_current_date,
        execute_python,
        execute_node,
        execute_shell,
        load_skill,
        read_resource,
        run_script
    ]
    return llm.bind_tools(tools)


def llm_node(state: AgentState) -> dict:
    """
    LLM Node: Calls model with bound tools.
    
    Returns:
        dict with updated messages (including AI response and tool calls)
    """
    llm = get_llm_with_tools()
    messages = state["messages"]
    
    response = llm.invoke(messages)
    
    return {
        "messages": [response]
    }


def tool_node(state: AgentState) -> dict:
    """
    Tool Node: Executes tool calls from LLM response.
    
    For code execution tools, returns pending_confirmation instead of executing.
    """
    messages = state["messages"]
    last_message = messages[-1]
    
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
    
    results = []
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]
        
        # Check if this is a code execution tool (needs HITL)
        if tool_name in ["execute_python", "execute_node", "execute_shell"]:
            return {
                "pending_confirmation": {
                    "type": tool_name,
                    "args": tool_args,
                    "tool_call_id": tool_id
                }
            }
        
        # run_script also needs HITL
        if tool_name == "run_script":
            result = run_script.invoke(tool_args)
            if isinstance(result, dict) and result.get("status") == "pending":
                return {
                    "pending_confirmation": {
                        "type": "run_script",
                        "args": tool_args,
                        "tool_call_id": tool_id,
                        "result": result
                    }
                }
        
        # Execute builtin tools
        if tool_name == "calculator":
            result = calculator.invoke(tool_args)
        elif tool_name == "get_current_time":
            result = get_current_time.invoke(tool_args)
        elif tool_name == "get_current_date":
            result = get_current_date.invoke(tool_args)
        elif tool_name == "load_skill":
            result = load_skill.invoke(tool_args)
        elif tool_name == "read_resource":
            result = read_resource.invoke(tool_args)
        elif tool_name == "run_script":
            result = result
        else:
            result = f"Unknown tool: {tool_name}"
        
        results.append(
            ToolMessage(content=str(result), tool_call_id=tool_id)
        )
    
    return {
        "messages": results
    }


def code_executor_node(state: AgentState) -> dict:
    """
    Code Executor Node: Executes code after HITL confirmation.
    
    This node is called when user confirms code execution.
    """
    confirmation_result = state.get("confirmation_result")
    
    if not confirmation_result or not confirmation_result.get("approved"):
        return {
            "messages": [
                ToolMessage(
                    content="Code execution rejected by user",
                    tool_call_id=confirmation_result.get("tool_call_id", "unknown") if confirmation_result else "unknown"
                )
            ]
        }
    
    pending = state["pending_confirmation"]
    exec_type = pending["type"]
    
    if exec_type == "execute_python":
        result = actually_execute_python(pending["args"]["code"])
    elif exec_type == "execute_shell":
        result = actually_execute_shell(pending["args"]["command"])
    elif exec_type == "execute_node":
        result = "Node.js execution not yet implemented"
    else:
        result = f"Unknown execution type: {exec_type}"
    
    return {
        "messages": [
            ToolMessage(
                content=result,
                tool_call_id=pending["tool_call_id"]
            )
        ],
        "pending_confirmation": None,
        "confirmation_result": None
    }
