from typing import Any, Literal

from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph

from breaking_change_sentinel.agent.nodes import (
    analyze_ast_node,
    generate_patch_node,
    retrieve_documentation_node,
    validate_patch_node,
)
from breaking_change_sentinel.agent.state import AgentState


def route_after_test(state: AgentState) -> Literal["generate_patch_node", "__end__"]:
    """
    Routes the graph based on the pytest execution results.
    """

    if state["test_passed"]:
        return "__end__"

    if state["iteration"] >= state["max_iterations"]:
        return "__end__"

    else:
        return "generate_patch_node"


def build_graph() -> CompiledStateGraph[AgentState, Any, Any, Any]:
    """
    Constructs and compiles the LangGraph state machine.
    """
    workflow = StateGraph(AgentState)

    workflow.add_node("analyze_ast_node", analyze_ast_node)
    workflow.add_node("retrieve_documentation_node", retrieve_documentation_node)
    workflow.add_node("generate_patch_node", generate_patch_node)
    workflow.add_node("validate_patch_node", validate_patch_node)

    workflow.set_entry_point("analyze_ast_node")

    workflow.add_edge("analyze_ast_node", "retrieve_documentation_node")
    workflow.add_edge("retrieve_documentation_node", "generate_patch_node")
    workflow.add_edge("generate_patch_node", "validate_patch_node")

    workflow.add_conditional_edges("validate_patch_node", route_after_test)

    return workflow.compile()
