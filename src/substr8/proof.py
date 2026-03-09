"""RunProof builder utilities."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from substr8_core import RunProof, verify_runproof, VerificationResult


class RunProofBuilder:
    """
    Builder for constructing RunProof artifacts manually.
    
    For most use cases, use instrument_graph() instead.
    This is for advanced scenarios where manual control is needed.
    """
    
    def __init__(self, agent_id: str, runtime: str = "custom"):
        self.agent_id = agent_id
        self.runtime = runtime
        self._events: list[dict[str, Any]] = []
    
    def add_event(self, event_type: str, payload: dict[str, Any] | None = None):
        """Add an event to the trace."""
        self._events.append({
            "type": event_type,
            "payload": payload or {},
        })
        return self
    
    def build(self) -> RunProof:
        """Build the RunProof artifact."""
        from substr8.context import RunContext
        
        ctx = RunContext(
            agent_id=self.agent_id,
            runtime=self.runtime,
        )
        
        for event in self._events:
            ctx.record_event(event["type"], event.get("payload"))
        
        return ctx.finalize()


def load_proof(path: str | Path) -> RunProof:
    """Load a RunProof from a file."""
    with open(path) as f:
        data = json.load(f)
    return RunProof.model_validate(data)


def verify_proof_file(path: str | Path) -> VerificationResult:
    """Verify a RunProof file."""
    with open(path) as f:
        data = json.load(f)
    return verify_runproof(data)
