from pathlib import Path

from breaking_change_sentinel.agent.graph import build_graph, route_after_test
from breaking_change_sentinel.agent.state import create_initial_state


def test_route_after_test_success() -> None:
    """Verifies that the graph ends when tests pass."""
    state = create_initial_state(
        file_path=Path("dummy.py"),
        source_code="print('hello')",
        target_module="pydantic",
    )
    state["test_passed"] = True

    route = route_after_test(state)

    # LangGraph uses the END constant (which equals "__end__") to terminate
    assert route == "__end__"


def test_route_after_test_failure() -> None:
    """Verifies that the graph loops back to patching when tests fail."""
    state = create_initial_state(
        file_path=Path("dummy.py"),
        source_code="print('hello')",
        target_module="pydantic",
    )
    state["test_passed"] = False

    route = route_after_test(state)

    assert route == "generate_patch_node"


def test_build_graph_compiles() -> None:
    """Verifies that the LangGraph state machine is constructed and compiles successfully."""
    # This will raise an exception if nodes or edges are misconfigured
    app = build_graph()

    # A compiled LangGraph app has a 'name' attribute (usually "LangGraph")
    assert app is not None
    assert hasattr(app, "invoke")


def test_route_after_test_max_iterations_reached() -> None:
    """Verifies that the graph stops when max_iterations is reached, even if tests fail."""
    state = create_initial_state(
        file_path=Path("dummy.py"),
        source_code="print('hello')",
        target_module="pydantic",
        max_iterations=3,
    )
    state["test_passed"] = False
    state["iteration"] = 3

    route = route_after_test(state)

    assert route == "__end__"
