"""Tests for RunContext."""

import pytest
from substr8.context import RunContext, run_context
from substr8_core import RunStatus, EventType


def test_run_context_creation():
    """Test basic context creation."""
    ctx = RunContext(agent_id="test/agent")
    
    assert ctx.agent_id == "test/agent"
    assert ctx.run_id.startswith("run_")
    assert ctx.runtime == "langgraph"


def test_record_event():
    """Test event recording."""
    ctx = RunContext(agent_id="test/agent")
    
    event_id = ctx.record_event("custom_event", {"key": "value"})
    
    assert event_id.startswith("evt_")
    assert ctx.event_count == 1


def test_event_chaining():
    """Test that events are properly chained."""
    ctx = RunContext(agent_id="test/agent")
    
    ctx.record_event("event_1")
    ctx.record_event("event_2")
    ctx.record_event("event_3")
    
    # Check prev_hash links
    assert ctx._events[0]["prev_hash"] is None
    assert ctx._events[1]["prev_hash"] == ctx._events[0]["entry_hash"]
    assert ctx._events[2]["prev_hash"] == ctx._events[1]["entry_hash"]


def test_finalize():
    """Test proof finalization."""
    ctx = RunContext(agent_id="test/agent")
    
    ctx.set_input({"query": "test"})
    ctx.record_event("processing")
    ctx.set_output({"result": "done"})
    
    proof = ctx.finalize()
    
    assert proof.header.proof_id.startswith("proof_")
    assert proof.header.run_id == ctx.run_id
    assert proof.header.agent_id == "test/agent"
    assert proof.header.status == RunStatus.COMPLETED
    assert len(proof.trace) == 3  # started + processing + completed


def test_fail():
    """Test failure handling."""
    ctx = RunContext(agent_id="test/agent")
    
    ctx.set_input({"query": "test"})
    ctx.fail("Something went wrong")
    proof = ctx.finalize()
    
    assert proof.header.status == RunStatus.FAILED


def test_run_context_manager():
    """Test context manager usage."""
    with run_context(agent_id="test/agent") as run:
        run.record_event("work_done")
        proof = run.finalize()
    
    assert proof.header.status == RunStatus.COMPLETED


def test_context_manager_exception():
    """Test context manager handles exceptions."""
    with pytest.raises(ValueError):
        with run_context(agent_id="test/agent") as run:
            run.record_event("before_error")
            raise ValueError("Test error")
