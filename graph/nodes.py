from typing import TypedDict
from graph.state import AgentState
from graph.llm import get_llm
from tools.builtin_tools import calculator, get_current_time, get_current_date
from tools.code_executors import execute_python, execute_node, execute_shell


def get_llm_with_tools():
    """Get LLM instance with tools bound."""
    llm = get_llm()
    tools = [
        calculator,
        get_current_time,
        get_current_date,
        execute_python,
        execute_node,
        execute_shell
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
    from langchain_core.messages import ToolMessage
    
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
        
        # Execute builtin tools
        if tool_name == "calculator":
            result = calculator.invoke(tool_args)
        elif tool_name == "get_current_time":
            result = get_current_time.invoke(tool_args)
        elif tool_name == "get_current_date":
            result = get_current_date.invoke(tool_args)
        else:
            result = f"Unknown tool: {tool_name}"
        
        results.append(
            ToolMessage(content=str(result), tool_call_id=tool_id)
        )
    
    return {
        "messages": results
    }
