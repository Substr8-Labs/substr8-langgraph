# substr8-langgraph

Substr8 instrumentation for LangGraph workflows. Generate cryptographically verifiable RunProof artifacts for every agent execution.

## Installation

```bash
pip install substr8-langgraph
```

## Quick Start

```python
from substr8.langgraph import instrument_graph
from myapp.graph import build_graph

# Wrap your existing graph
graph = instrument_graph(
    build_graph(),
    agent_id="claims/orchestrator",
)

# Execute as normal
result = graph.invoke({"claim_id": "CLM-1001"})

# Access standard output
print(result["output"])

# Access proof metadata
print(result["run_id"])      # run_01H...
print(result["proof_id"])    # proof_01H...
print(result["verify_url"])  # https://verify.substr8labs.com/p/...
```

## What You Get

- **Automatic event capture** — Node starts, tool calls, state transitions
- **Cryptographic integrity** — Hash chain + Merkle root + Ed25519 signature
- **Portable artifacts** — Export `.runproof.json` for audit/compliance
- **Zero migration** — Keep using LangGraph as normal

## Explicit Run Context

For more control:

```python
from substr8.langgraph import instrument_graph
from substr8 import run_context

graph = instrument_graph(build_graph(), agent_id="research/agent")

with run_context(agent_id="research/agent") as run:
    result = graph.invoke({"topic": "AI safety"})
    
    # Add custom events
    run.record_event("approval_requested", {"reviewer": "human"})
    
    # Finalize
    proof = run.finalize()

proof.save("my-run.runproof.json")
```

## Configuration

```python
graph = instrument_graph(
    graph,
    agent_id="claims/orchestrator",
    project="claims-app",
    redact_inputs="hash",      # hash | partial | embed
    redact_outputs="hash",     # hash | partial | embed
    output_dir=".substr8/runs",
    publish=False,             # Auto-publish to registry
    multi_agent_mode="single", # single | parent_child
)
```

## Verification

```bash
# CLI verification
substr8 proof verify my-run.runproof.json

# Or visit
# https://verify.substr8labs.com
```

## Links

- [Documentation](https://docs.substr8labs.com)
- [RunProof Spec](https://github.com/Substr8-Labs/substr8-core)
- [Verification Site](https://verify.substr8labs.com)
