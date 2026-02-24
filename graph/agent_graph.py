from langgraph.graph import StateGraph, END
from graph.state import AgentState
from graph.nodes import llm_node, tool_node, code_executor_node


def create_agent_graph():
    """Create the LangGraph state machine."""
    
    builder = StateGraph(AgentState)
    
    # Add nodes
    builder.add_node("llm", llm_node)
    builder.add_node("tool", tool_node)
    builder.add_node("code_executor", code_executor_node)
    
    builder.set_entry_point("llm")
    
    def should_continue(state: AgentState):
        """Determine next step based on LLM response."""
        messages = state["messages"]
        last_message = messages[-1]
        
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tool"
        
        return END
    
    builder.add_conditional_edges(
        "llm",
        should_continue,
        {"tool": "tool", END: END}
    )
    
    def after_tool(state: AgentState):
        """After tool execution, check if waiting for confirmation."""
        if state.get("pending_confirmation"):
            return "wait_confirmation"
        return "llm"
    
    builder.add_conditional_edges(
        "tool",
        after_tool,
        {
            "wait_confirmation": "code_executor",
            "llm": "llm"
        }
    )
    
    # After code executor, go back to LLM
    builder.add_edge("code_executor", "llm")
    
    return builder.compile()


# Create graph instance
agent_graph = create_agent_graph()
