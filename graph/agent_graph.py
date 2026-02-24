from langgraph.graph import StateGraph, END
from graph.state import AgentState
from graph.nodes import llm_node, tool_node


def create_agent_graph():
    """Create the LangGraph state machine."""
    
    builder = StateGraph(AgentState)
    
    # Add nodes
    builder.add_node("llm", llm_node)
    builder.add_node("tool", tool_node)
    
    # Set entry point
    builder.set_entry_point("llm")
    
    # Add edges
    def should_continue(state: AgentState):
        """Determine next step based on LLM response."""
        messages = state["messages"]
        last_message = messages[-1]
        
        # Check if there are tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tool"
        
        return END
    
    builder.add_conditional_edges(
        "llm",
        should_continue,
        {
            "tool": "tool",
            END: END
        }
    )
    
    # After tool execution, go back to LLM
    builder.add_edge("tool", "llm")
    
    return builder.compile()


# Create graph instance
agent_graph = create_agent_graph()
