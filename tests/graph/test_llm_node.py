import pytest
from graph.llm import get_llm


def test_get_llm_returns_instance():
    llm = get_llm()
    assert llm is not None
    assert hasattr(llm, "invoke")


def test_get_llm_streams():
    llm = get_llm()
    chunks = list(llm.stream("Hello"))
    assert len(chunks) > 0
