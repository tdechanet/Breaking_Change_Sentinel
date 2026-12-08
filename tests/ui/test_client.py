"""Unit tests for the Streamlit UI HTTP client and diff helper."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from breaking_change_sentinel.api.schemas import RefactorResponse
from breaking_change_sentinel.ui.client import (
    generate_unified_diff,
    request_refactoring,
)


def test_generate_unified_diff_shows_changes() -> None:
    """Verifies unified diff format with headers and added/removed lines."""
    original = "from pydantic import validator\nx = 1\n"
    patched = "from pydantic import field_validator\nx = 1\n"

    diff = generate_unified_diff(original, patched, filename="user.py")

    assert "--- a/user.py" in diff
    assert "+++ b/user.py" in diff
    assert "-from pydantic import validator" in diff
    assert "+from pydantic import field_validator" in diff


def test_generate_unified_diff_identical_code_returns_empty() -> None:
    """Verifies identical inputs produce an empty diff string."""
    code = "from pydantic import BaseModel\n"
    assert generate_unified_diff(code, code) == ""


@patch("breaking_change_sentinel.ui.client.httpx.post")
def test_request_refactoring_success(mock_post: MagicMock) -> None:
    """Verifies trailing-slash normalization, payload serialization, and response parsing."""
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "patched_code": "from pydantic import field_validator",
        "test_passed": True,
        "test_output": "1 passed",
        "iterations": 1,
    }
    mock_post.return_value = mock_response

    result = request_refactoring(
        api_url="http://localhost:8000/",
        source_code="from pydantic import validator",
        target_module="pydantic",
        filename="user.py",
        max_iterations=2,
        timeout=90.0,
    )

    assert isinstance(result, RefactorResponse)
    assert result.patched_code == "from pydantic import field_validator"
    assert result.test_passed is True
    assert result.iterations == 1

    mock_post.assert_called_once_with(
        "http://localhost:8000/api/v1/refactor",
        json={
            "source_code": "from pydantic import validator",
            "target_module": "pydantic",
            "filename": "user.py",
            "max_iterations": 2,
        },
        timeout=90.0,
    )
    mock_response.raise_for_status.assert_called_once()


@patch("breaking_change_sentinel.ui.client.httpx.post")
def test_request_refactoring_propagates_http_error(mock_post: MagicMock) -> None:
    """Verifies non-2xx API responses raise httpx.HTTPStatusError."""
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        message="Bad Request",
        request=httpx.Request("POST", "http://localhost:8000/api/v1/refactor"),
        response=httpx.Response(400),
    )
    mock_post.return_value = mock_response

    with pytest.raises(httpx.HTTPStatusError):
        request_refactoring(
            api_url="http://localhost:8000",
            source_code="   ",
            target_module="pydantic",
        )
