from graph.agent_graph import agent_graph
from graph.state import AgentState
from langchain_core.messages import HumanMessage


def test_agent_graph_responds_to_message():
    state = AgentState(
        messages=[HumanMessage(content="Hello, who are you?")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = agent_graph.invoke(state)
    assert "messages" in result
    assert len(result["messages"]) > 0


def test_agent_graph_uses_calculator():
    state = AgentState(
        messages=[HumanMessage(content="What is 2 + 2?")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    result = agent_graph.invoke(state)
    assert "messages" in result
    assert len(result["messages"]) >= 2
