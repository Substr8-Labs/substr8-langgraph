"""Run context management for Substr8."""

from __future__ import annotations

import os
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Any, Generator

from substr8_core import (
    RunProof,
    RunProofHeader,
    TraceEntry,
    EventType,
    RunStatus,
    TriggerType,
    Identity,
    Signer,
    Context,
    Outputs,
    Commitments,
    Signature,
    sha256_json,
    compute_entry_hash,
    compute_merkle_root,
    KeyPair,
)


def _generate_id(prefix: str) -> str:
    """Generate a prefixed unique ID."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _now() -> datetime:
    """Get current UTC timestamp."""
    return datetime.now(timezone.utc)


@dataclass
class RunContext:
    """
    Live execution context for a Substr8-instrumented run.
    
    Collects events during execution and finalizes into a RunProof.
    """
    
    agent_id: str
    run_id: str = field(default_factory=lambda: _generate_id("run"))
    runtime: str = "langgraph"
    runtime_version: str | None = None
    project: str | None = None
    
    # Event collection
    _events: list[dict[str, Any]] = field(default_factory=list)
    _started_at: datetime | None = None
    _ended_at: datetime | None = None
    _status: RunStatus = RunStatus.RUNNING
    _input_hash: str | None = None
    _output_hash: str | None = None
    _output: Any = None
    
    # Configuration
    redact_inputs: str = "hash"
    redact_outputs: str = "hash"
    output_dir: str = ".substr8/runs"
    
    # Signer
    _signer: KeyPair | None = None
    
    def __post_init__(self):
        self._started_at = _now()
        self._signer = KeyPair.generate(f"local_{self.run_id[:8]}")
    
    @property
    def event_count(self) -> int:
        return len(self._events)
    
    def record_event(
        self,
        event_type: str | EventType,
        payload: dict[str, Any] | None = None,
        *,
        event_id: str | None = None,
    ) -> str:
        """
        Record an event in the trace.
        
        Args:
            event_type: Event type (string or EventType enum)
            payload: Optional payload data
            event_id: Optional custom event ID
        
        Returns:
            The event ID
        """
        if isinstance(event_type, EventType):
            event_type = event_type.value
        
        event_id = event_id or _generate_id("evt")
        seq = len(self._events) + 1
        timestamp = _now().isoformat()
        
        # Get previous hash
        prev_hash = None
        if self._events:
            prev_hash = self._events[-1].get("entry_hash")
        
        # Hash payload
        payload_hash = sha256_json(payload) if payload else None
        
        # Compute entry hash
        entry_hash = compute_entry_hash(
            seq=seq,
            event_type=event_type,
            timestamp=timestamp,
            prev_hash=prev_hash,
            payload_hash=payload_hash,
        )
        
        event = {
            "seq": seq,
            "event_id": event_id,
            "type": event_type,
            "timestamp": timestamp,
            "prev_hash": prev_hash,
            "payload_hash": payload_hash,
            "entry_hash": entry_hash,
            "payload": payload,
        }
        
        self._events.append(event)
        return event_id
    
    def set_input(self, input_data: Any) -> None:
        """Record input data (hashed by default)."""
        self._input_hash = sha256_json(input_data)
        self.record_event(EventType.RUN_STARTED, {"input_hash": self._input_hash})
    
    def set_output(self, output_data: Any) -> None:
        """Record output data (hashed by default)."""
        self._output = output_data
        self._output_hash = sha256_json(output_data)
    
    def fail(self, error: Exception | str) -> None:
        """Mark the run as failed."""
        self._status = RunStatus.FAILED
        self._ended_at = _now()
        
        error_msg = str(error) if isinstance(error, Exception) else error
        self.record_event(EventType.RUN_FAILED, {"error": error_msg})
    
    def finalize(self) -> RunProof:
        """
        Finalize the run and generate a RunProof.
        
        Returns:
            The finalized RunProof
        """
        self._ended_at = _now()
        
        if self._status == RunStatus.RUNNING:
            self._status = RunStatus.COMPLETED
            self.record_event(EventType.RUN_COMPLETED, {"output_hash": self._output_hash})
        
        # Build trace entries
        trace = [
            TraceEntry(
                seq=e["seq"],
                event_id=e["event_id"],
                type=EventType(e["type"]) if e["type"] in [et.value for et in EventType] else e["type"],
                timestamp=datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")),
                prev_hash=e["prev_hash"],
                payload_hash=e["payload_hash"],
                entry_hash=e["entry_hash"],
            )
            for e in self._events
        ]
        
        # Compute Merkle root
        entry_hashes = [e["entry_hash"] for e in self._events]
        event_root = compute_merkle_root(entry_hashes)
        
        # Build proof
        proof_id = _generate_id("proof")
        
        header = RunProofHeader(
            proof_id=proof_id,
            run_id=self.run_id,
            agent_id=self.agent_id,
            runtime=self.runtime,
            runtime_version=self.runtime_version,
            started_at=self._started_at,
            ended_at=self._ended_at,
            status=self._status,
        )
        
        identity = Identity(
            signer=Signer(
                key_id=self._signer.key_id,
                public_key=self._signer.public_key_hex,
                issuer="local",
            )
        )
        
        context = Context(
            trigger_type=TriggerType.API,
            input_hash=self._input_hash or sha256_json({}),
        )
        
        outputs = Outputs(
            result_hash=self._output_hash or sha256_json({}),
        )
        
        # Compute proof hash (hash of everything except signature)
        proof_content = {
            "header": header.model_dump(mode="json"),
            "identity": identity.model_dump(mode="json"),
            "context": context.model_dump(mode="json"),
            "trace": [t.model_dump(mode="json") for t in trace],
            "outputs": outputs.model_dump(mode="json"),
            "event_root": event_root,
        }
        proof_hash = sha256_json(proof_content)
        
        # Sign
        signature_value = self._signer.sign_str(proof_hash)
        
        commitments = Commitments(
            event_root=event_root,
            proof_hash=proof_hash,
            signature=Signature(
                algorithm="ed25519",
                value=signature_value,
            ),
        )
        
        proof = RunProof(
            header=header,
            identity=identity,
            context=context,
            trace=trace,
            outputs=outputs,
            commitments=commitments,
        )
        
        # Save locally
        self._save_proof(proof)
        
        return proof
    
    def _save_proof(self, proof: RunProof) -> str:
        """Save proof to local directory."""
        os.makedirs(self.output_dir, exist_ok=True)
        
        filename = f"{self.run_id}.runproof.json"
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, "w") as f:
            f.write(proof.model_dump_json(indent=2))
        
        return filepath


# Global context stack
_context_stack: list[RunContext] = []


def get_current_context() -> RunContext | None:
    """Get the current run context, if any."""
    return _context_stack[-1] if _context_stack else None


@contextmanager
def run_context(
    agent_id: str,
    *,
    runtime: str = "langgraph",
    project: str | None = None,
    redact_inputs: str = "hash",
    redact_outputs: str = "hash",
    output_dir: str = ".substr8/runs",
) -> Generator[RunContext, None, None]:
    """
    Context manager for explicit run control.
    
    Usage:
        with run_context(agent_id="my/agent") as run:
            result = graph.invoke(input)
            run.record_event("custom_event", {"key": "value"})
            proof = run.finalize()
    """
    ctx = RunContext(
        agent_id=agent_id,
        runtime=runtime,
        project=project,
        redact_inputs=redact_inputs,
        redact_outputs=redact_outputs,
        output_dir=output_dir,
    )
    
    _context_stack.append(ctx)
    try:
        yield ctx
    except Exception as e:
        ctx.fail(e)
        raise
    finally:
        _context_stack.pop()
