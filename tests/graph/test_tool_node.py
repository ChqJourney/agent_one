from graph.nodes import tool_node
from graph.state import AgentState
from langchain_core.messages import AIMessage


def test_tool_node_executes_calculator():
    state = AgentState(
        messages=[
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "calculator",
                    "args": {"expression": "2 + 2"},
                    "id": "call_1"
                }]
            )
        ],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = tool_node(state)
    assert "messages" in result
    assert len(result["messages"]) == 1


def test_tool_node_pending_for_code_execution():
    state = AgentState(
        messages=[
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "execute_python",
                    "args": {"code": "print('hello')"},
                    "id": "call_1"
                }]
            )
        ],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = tool_node(state)
    assert result["pending_confirmation"] is not None
    assert result["pending_confirmation"]["type"] == "execute_python"
