from typing import Annotated, TypedDict, Sequence
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State for the document extractor agent."""
    
    messages: Annotated[Sequence[BaseMessage], add_messages]
    active_skills: list[str]
    pending_confirmation: dict | None
    confirmation_result: dict | None
