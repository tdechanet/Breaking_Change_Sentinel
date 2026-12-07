"""FastAPI application exposing the Breaking Change Sentinel agent."""

import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from breaking_change_sentinel.agent.graph import build_graph
from breaking_change_sentinel.agent.state import create_initial_state
from breaking_change_sentinel.api.schemas import RefactorRequest, RefactorResponse

load_dotenv()

app = FastAPI(
    title="Breaking Change Sentinel API",
    description="Autonomous agent for migrating deprecated Python code.",
    version="0.1.0",
)

# Compile the LangGraph state machine once at startup
agent_workflow = build_graph()


@app.get("/health")
def health_check() -> dict[str, str]:
    """Liveness probe used by Docker and cloud platforms."""
    return {"status": "ok"}


@app.post("/api/v1/refactor", response_model=RefactorResponse)
def refactor_code(request: RefactorRequest) -> RefactorResponse:
    """Analyzes, refactors, and validates deprecated Python code."""

    safe_filename = Path(request.filename).name or "api_target.py"

    with tempfile.TemporaryDirectory() as tmp_dir:
        temp_file_path = Path(tmp_dir) / safe_filename
        temp_file_path.write_text(request.source_code)

        try:
            initial_state = create_initial_state(
                temp_file_path,
                request.source_code,
                request.target_module,
                max_iterations=request.max_iterations,
            )

            final_state = agent_workflow.invoke(initial_state)

        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return RefactorResponse(
            patched_code=final_state.get("patched_code", request.source_code),
            test_output=final_state["test_output"],
            test_passed=final_state["test_passed"],
            iterations=final_state["iteration"],
        )
    # -------------------------------------------------------------------------
    # TODO (Active Coding):
    # 1. Sanitize `request.filename` against path traversal using Path(...).name
    #    (fallback to "api_target.py" if the result is empty).
    # 2. Open a `with tempfile.TemporaryDirectory() as tmp_dir:` block.
    # 3. Build `temp_file_path = Path(tmp_dir) / safe_filename` and write
    #    `request.source_code` into it.
    # 4. Inside a `try / except ValueError as exc:` block:
    #    - Call `create_initial_state(...)` with `temp_file_path`,
    #      `request.source_code`, `request.target_module`, and `request.max_iterations`.
    #    - Invoke `final_state = agent_workflow.invoke(initial_state)`.
    #    - On ValueError, raise `HTTPException(status_code=400, detail=str(exc)) from exc`.
    # 5. Return a `RefactorResponse` mapped from `final_state`
    #    (fallback `patched_code` to `request.source_code` if None).
    # -------------------------------------------------------------------------
