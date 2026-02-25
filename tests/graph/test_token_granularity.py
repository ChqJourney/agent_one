"""
Test for token granularity in streaming API.

This test verifies that the LLM's streaming events generate tokens
at a sufficiently granular level to provide a good typing effect.
"""

import pytest
from graph.agent_graph import agent_graph
from graph.state import AgentState
from langchain_core.messages import HumanMessage


@pytest.mark.asyncio
async def test_token_granularity():
    """Test that token events are sufficiently granular."""
    state = AgentState(
        messages=[HumanMessage(content="Count from 1 to 5")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    token_events = []
    async for event in agent_graph.astream_events(state, version="v2"):
        if event["event"] == "on_chat_model_stream":
            chunk = event["data"].get("chunk")
            if chunk and hasattr(chunk, "content"):
                token_events.append(chunk.content)
    
    # Assertions
    assert len(token_events) > 3, f"Expected more than 3 token events, got {len(token_events)}"
    
    # Check average token length (should be reasonably small)
    avg_length = sum(len(t) for t in token_events) / len(token_events)
    assert avg_length < 50, f"Average token length too large: {avg_length}"


@pytest.mark.asyncio
async def test_token_events_exist():
    """Test that on_chat_model_stream events are generated."""
    state = AgentState(
        messages=[HumanMessage(content="Say hello")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    stream_events = []
    async for event in agent_graph.astream_events(state, version="v2"):
        stream_events.append(event["event"])
    
    # Verify that on_chat_model_stream events are present
    assert "on_chat_model_stream" in stream_events, "No on_chat_model_stream events found"


@pytest.mark.asyncio
async def test_streaming_chain_events():
    """Test the overall streaming event chain."""
    state = AgentState(
        messages=[HumanMessage(content="What is 2+2?")],
        active_skills=[],
        pending_confirmation=None,
        confirmation_result=None
    )
    
    events_by_type = {}
    async for event in agent_graph.astream_events(state, version="v2"):
        event_type = event["event"]
        if event_type not in events_by_type:
            events_by_type[event_type] = 0
        events_by_type[event_type] += 1
    
    # Verify expected event types are present
    print(f"Event distribution: {events_by_type}")
    
    # Should have chain start/end events
    assert "on_chain_start" in events_by_type, "Missing on_chain_start"
    assert "on_chain_end" in events_by_type, "Missing on_chain_end"
