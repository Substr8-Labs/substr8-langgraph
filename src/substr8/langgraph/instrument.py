"""LangGraph graph instrumentation."""

from __future__ import annotations

from typing import Any, Callable
from functools import wraps

from substr8_core import EventType
from substr8.context import RunContext, get_current_context, _context_stack


class InstrumentedGraph:
    """
    A LangGraph graph wrapped with Substr8 instrumentation.
    
    Automatically captures execution events and generates RunProof artifacts.
    """
    
    def __init__(
        self,
        graph: Any,
        *,
        agent_id: str,
        project: str | None = None,
        runtime: str = "langgraph",
        runtime_version: str | None = None,
        emit_runproof: bool = True,
        auto_finalize: bool = True,
        output_dir: str = ".substr8/runs",
        redact_inputs: str = "hash",
        redact_outputs: str = "hash",
        publish: bool = False,
        multi_agent_mode: str = "single",
    ):
        self._graph = graph
        self._agent_id = agent_id
        self._project = project
        self._runtime = runtime
        self._runtime_version = runtime_version
        self._emit_runproof = emit_runproof
        self._auto_finalize = auto_finalize
        self._output_dir = output_dir
        self._redact_inputs = redact_inputs
        self._redact_outputs = redact_outputs
        self._publish = publish
        self._multi_agent_mode = multi_agent_mode
    
    def invoke(self, input: dict[str, Any], **kwargs) -> dict[str, Any]:
        """
        Invoke the graph with Substr8 instrumentation.
        
        Args:
            input: Input data for the graph
            **kwargs: Additional arguments passed to the underlying graph
        
        Returns:
            Dictionary containing:
            - output: The graph's output
            - run_id: Unique run identifier
            - proof_id: Unique proof identifier
            - proof_status: "finalized" or "pending"
            - verify_url: URL to verify the proof
        """
        # Check if we're in an existing context
        existing_ctx = get_current_context()
        
        if existing_ctx:
            # Use existing context (nested invocation)
            return self._invoke_in_context(existing_ctx, input, **kwargs)
        
        # Create new context
        ctx = RunContext(
            agent_id=self._agent_id,
            runtime=self._runtime,
            runtime_version=self._runtime_version,
            project=self._project,
            redact_inputs=self._redact_inputs,
            redact_outputs=self._redact_outputs,
            output_dir=self._output_dir,
        )
        
        _context_stack.append(ctx)
        
        try:
            result = self._invoke_in_context(ctx, input, **kwargs)
            
            if self._auto_finalize and self._emit_runproof:
                proof = ctx.finalize()
                
                result["proof_id"] = proof.header.proof_id
                result["proof_status"] = "finalized"
                result["verify_url"] = f"https://verify.substr8labs.com/p/{proof.header.proof_id}"
            
            return result
            
        except Exception as e:
            ctx.fail(e)
            if self._auto_finalize and self._emit_runproof:
                ctx.finalize()
            raise
        finally:
            _context_stack.pop()
    
    def _invoke_in_context(
        self,
        ctx: RunContext,
        input: dict[str, Any],
        **kwargs
    ) -> dict[str, Any]:
        """Execute graph invocation within a context."""
        
        # Record input
        ctx.set_input(input)
        
        # Invoke underlying graph
        output = self._graph.invoke(input, **kwargs)
        
        # Record output
        ctx.set_output(output)
        
        return {
            "output": output,
            "run_id": ctx.run_id,
            "proof_id": None,  # Set after finalization
            "proof_status": "pending",
            "verify_url": None,
        }
    
    async def ainvoke(self, input: dict[str, Any], **kwargs) -> dict[str, Any]:
        """Async version of invoke."""
        # Check if we're in an existing context
        existing_ctx = get_current_context()
        
        if existing_ctx:
            return await self._ainvoke_in_context(existing_ctx, input, **kwargs)
        
        ctx = RunContext(
            agent_id=self._agent_id,
            runtime=self._runtime,
            runtime_version=self._runtime_version,
            project=self._project,
            redact_inputs=self._redact_inputs,
            redact_outputs=self._redact_outputs,
            output_dir=self._output_dir,
        )
        
        _context_stack.append(ctx)
        
        try:
            result = await self._ainvoke_in_context(ctx, input, **kwargs)
            
            if self._auto_finalize and self._emit_runproof:
                proof = ctx.finalize()
                
                result["proof_id"] = proof.header.proof_id
                result["proof_status"] = "finalized"
                result["verify_url"] = f"https://verify.substr8labs.com/p/{proof.header.proof_id}"
            
            return result
            
        except Exception as e:
            ctx.fail(e)
            if self._auto_finalize and self._emit_runproof:
                ctx.finalize()
            raise
        finally:
            _context_stack.pop()
    
    async def _ainvoke_in_context(
        self,
        ctx: RunContext,
        input: dict[str, Any],
        **kwargs
    ) -> dict[str, Any]:
        """Async execution within context."""
        ctx.set_input(input)
        
        output = await self._graph.ainvoke(input, **kwargs)
        
        ctx.set_output(output)
        
        return {
            "output": output,
            "run_id": ctx.run_id,
            "proof_id": None,
            "proof_status": "pending",
            "verify_url": None,
        }
    
    def stream(self, input: dict[str, Any], **kwargs):
        """Stream version - wraps underlying stream with event capture."""
        ctx = RunContext(
            agent_id=self._agent_id,
            runtime=self._runtime,
            project=self._project,
            output_dir=self._output_dir,
        )
        
        _context_stack.append(ctx)
        ctx.set_input(input)
        
        try:
            for chunk in self._graph.stream(input, **kwargs):
                # Record streaming event
                ctx.record_event("stream_chunk", {"chunk_type": type(chunk).__name__})
                yield chunk
            
            if self._auto_finalize and self._emit_runproof:
                ctx.finalize()
                
        except Exception as e:
            ctx.fail(e)
            if self._auto_finalize:
                ctx.finalize()
            raise
        finally:
            _context_stack.pop()
    
    # Passthrough for other methods
    def __getattr__(self, name: str) -> Any:
        return getattr(self._graph, name)


def instrument_graph(
    graph: Any,
    *,
    agent_id: str,
    project: str | None = None,
    runtime: str = "langgraph",
    runtime_version: str | None = None,
    emit_runproof: bool = True,
    auto_finalize: bool = True,
    output_dir: str = ".substr8/runs",
    redact_inputs: str = "hash",
    redact_outputs: str = "hash",
    publish: bool = False,
    multi_agent_mode: str = "single",
) -> InstrumentedGraph:
    """
    Wrap a LangGraph graph with Substr8 instrumentation.
    
    Args:
        graph: The LangGraph graph to instrument
        agent_id: Canonical agent identifier (e.g., "claims/orchestrator")
        project: Optional project/app identifier
        runtime: Runtime identifier (default: "langgraph")
        runtime_version: Runtime version
        emit_runproof: Whether to generate proofs
        auto_finalize: Automatically finalize after completion
        output_dir: Local path for run artifacts
        redact_inputs: Input redaction mode (hash|partial|embed)
        redact_outputs: Output redaction mode (hash|partial|embed)
        publish: Auto-publish proofs to registry
        multi_agent_mode: "single" or "parent_child"
    
    Returns:
        InstrumentedGraph wrapping the original graph
    
    Example:
        graph = instrument_graph(
            build_graph(),
            agent_id="claims/orchestrator",
        )
        
        result = graph.invoke({"claim_id": "CLM-1001"})
        print(result["proof_id"])
    """
    return InstrumentedGraph(
        graph,
        agent_id=agent_id,
        project=project,
        runtime=runtime,
        runtime_version=runtime_version,
        emit_runproof=emit_runproof,
        auto_finalize=auto_finalize,
        output_dir=output_dir,
        redact_inputs=redact_inputs,
        redact_outputs=redact_outputs,
        publish=publish,
        multi_agent_mode=multi_agent_mode,
    )
