"""
Basic usage example for substr8-langgraph.

This example shows how to instrument a simple LangGraph workflow
and generate a RunProof artifact.
"""

from substr8.langgraph import instrument_graph
from substr8 import run_context


# Mock graph for demonstration
# In real usage, this would be your LangGraph StateGraph
class SimpleGraph:
    def invoke(self, input: dict) -> dict:
        # Simulate some work
        query = input.get("query", "")
        return {
            "answer": f"Processed: {query}",
            "confidence": 0.95,
        }


def basic_example():
    """Basic instrumentation example."""
    
    # Build your graph (normally: build_graph())
    graph = SimpleGraph()
    
    # Instrument with Substr8
    graph = instrument_graph(
        graph,
        agent_id="examples/basic",
        output_dir=".substr8/runs",
    )
    
    # Invoke as normal
    result = graph.invoke({"query": "What is the capital of France?"})
    
    # Standard output
    print("Output:", result["output"])
    
    # Proof metadata
    print("Run ID:", result["run_id"])
    print("Proof ID:", result["proof_id"])
    print("Status:", result["proof_status"])
    print("Verify URL:", result["verify_url"])


def explicit_context_example():
    """Example with explicit run context control."""
    
    graph = SimpleGraph()
    graph = instrument_graph(graph, agent_id="examples/explicit")
    
    with run_context(agent_id="examples/explicit") as run:
        # Execute
        result = graph.invoke({"query": "Complex query"})
        
        # Add custom events
        run.record_event("review_requested", {
            "reviewer": "human",
            "reason": "high_value_decision",
        })
        
        run.record_event("review_completed", {
            "approved": True,
            "reviewer_id": "user_123",
        })
        
        # Finalize manually
        proof = run.finalize()
    
    print(f"Generated proof with {len(proof.trace)} events")
    print(f"Proof hash: {proof.commitments.proof_hash}")


if __name__ == "__main__":
    print("=== Basic Example ===")
    basic_example()
    
    print("\n=== Explicit Context Example ===")
    explicit_context_example()
