"""Tests for graph instrumentation."""

import pytest
from unittest.mock import Mock, MagicMock

from substr8.langgraph import instrument_graph


class MockGraph:
    """Mock LangGraph graph for testing."""
    
    def invoke(self, input: dict, **kwargs) -> dict:
        return {"result": f"processed {input.get('query', '')}"}
    
    async def ainvoke(self, input: dict, **kwargs) -> dict:
        return {"result": f"async processed {input.get('query', '')}"}


def test_instrument_graph():
    """Test basic graph instrumentation."""
    graph = MockGraph()
    
    instrumented = instrument_graph(
        graph,
        agent_id="test/orchestrator",
    )
    
    assert instrumented._agent_id == "test/orchestrator"


def test_invoke_returns_proof_metadata():
    """Test that invoke returns proof metadata."""
    graph = MockGraph()
    
    instrumented = instrument_graph(
        graph,
        agent_id="test/orchestrator",
        output_dir="/tmp/substr8-test",
    )
    
    result = instrumented.invoke({"query": "hello"})
    
    assert "output" in result
    assert "run_id" in result
    assert "proof_id" in result
    assert "proof_status" in result
    assert "verify_url" in result
    
    assert result["output"]["result"] == "processed hello"
    assert result["run_id"].startswith("run_")
    assert result["proof_id"].startswith("proof_")
    assert result["proof_status"] == "finalized"
    assert "verify.substr8labs.com" in result["verify_url"]


def test_invoke_no_proof():
    """Test invoke with proof generation disabled."""
    graph = MockGraph()
    
    instrumented = instrument_graph(
        graph,
        agent_id="test/orchestrator",
        emit_runproof=False,
    )
    
    result = instrumented.invoke({"query": "hello"})
    
    assert result["output"]["result"] == "processed hello"
    assert result["proof_id"] is None


def test_passthrough():
    """Test that unknown attributes pass through to underlying graph."""
    graph = MockGraph()
    graph.custom_attr = "test_value"
    
    instrumented = instrument_graph(graph, agent_id="test/agent")
    
    assert instrumented.custom_attr == "test_value"


@pytest.mark.asyncio
async def test_ainvoke():
    """Test async invocation."""
    graph = MockGraph()
    
    instrumented = instrument_graph(
        graph,
        agent_id="test/orchestrator",
        output_dir="/tmp/substr8-test",
    )
    
    result = await instrumented.ainvoke({"query": "async hello"})
    
    assert result["output"]["result"] == "async processed async hello"
    assert result["proof_id"].startswith("proof_")
