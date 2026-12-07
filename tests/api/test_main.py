"""Unit tests for the FastAPI endpoints."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from breaking_change_sentinel.api.main import app

client = TestClient(app)


def test_health_check() -> None:
    """Verifies that the health endpoint responds with HTTP 200."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("breaking_change_sentinel.api.main.agent_workflow.invoke")
def test_refactor_endpoint_success(mock_invoke: MagicMock) -> None:
    """Verifies successful refactoring response, schema serialization, and path sanitization."""
    mock_invoke.return_value = {
        "patched_code": "from pydantic import BaseModel, field_validator",
        "test_passed": True,
        "test_output": "1 passed",
        "iteration": 1,
    }

    payload = {
        "source_code": "from pydantic import BaseModel, validator",
        "target_module": "pydantic",
        "filename": "../../malicious_target.py",
    }

    response = client.post("/api/v1/refactor", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert data["patched_code"] == "from pydantic import BaseModel, field_validator"
    assert data["test_passed"] is True
    assert data["test_output"] == "1 passed"
    assert data["iterations"] == 1
    mock_invoke.assert_called_once()

    called_state = mock_invoke.call_args[0][0]
    assert called_state["file_path"].name == "malicious_target.py"
    assert ".." not in str(called_state["file_path"])


def test_refactor_endpoint_rejects_empty_source_code() -> None:
    """Verifies Pydantic v2 input validation returns 422 on empty code."""
    payload = {
        "source_code": "",
        "target_module": "pydantic",
    }

    response = client.post("/api/v1/refactor", json=payload)

    assert response.status_code == 422


def test_refactor_endpoint_rejects_whitespace_only_source_code() -> None:
    """Verifies ValueError from state initialization is mapped to HTTP 400."""
    payload = {
        "source_code": "   \n  ",
        "target_module": "pydantic",
    }

    response = client.post("/api/v1/refactor", json=payload)

    assert response.status_code == 400
