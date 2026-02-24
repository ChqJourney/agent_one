from graph.state import AgentState


def test_agent_state_initialization():
    state = AgentState(
        messages=[],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    assert state["messages"] == []
    assert state["active_skills"] == []
    assert state["pending_confirmation"] is None


def test_agent_state_with_messages():
    from langchain_core.messages import HumanMessage
    
    state = AgentState(
        messages=[HumanMessage(content="Hello")],
        active_skills=["document_extractor"],
        pending_confirmation=None,
        confirmation_result=None
    )
    assert len(state["messages"]) == 1
    assert "document_extractor" in state["active_skills"]
