"""HTTP client and diff utilities powering the Streamlit frontend."""

import difflib

import httpx

from breaking_change_sentinel.api.schemas import RefactorResponse

PRESET_EXAMPLES: dict[str, str] = {
    "Field Validator (@validator -> @field_validator)": (
        "from pydantic import BaseModel, validator\n\n"
        "class User(BaseModel):\n"
        "    name: str\n\n"
        "    @validator('name')\n"
        "    def name_must_be_capitalized(cls, v):\n"
        "        return v.capitalize()\n"
    ),
    "Root Validator & Config (class Config -> ConfigDict)": (
        "from pydantic import BaseModel, root_validator\n\n"
        "class Item(BaseModel):\n"
        "    price: float\n"
        "    tax: float\n\n"
        "    class Config:\n"
        "        frozen = True\n\n"
        "    @root_validator\n"
        "    def check_totals(cls, values):\n"
        "        if values.get('tax', 0) > values.get('price', 0):\n"
        "            raise ValueError('tax cannot exceed price')\n"
        "        return values\n"
    ),
}


def generate_unified_diff(
    original_code: str,
    patched_code: str,
    filename: str = "target.py",
) -> str:
    """Computes a Git-style unified diff between original and patched source code.

    Args:
        original_code: Raw source code before migration.
        patched_code: Refactored source code returned by the agent.
        filename: Filename displayed in the diff headers.

    Returns:
        Unified diff string, or an empty string if both inputs are identical.
    """

    diffs = difflib.unified_diff(
        original_code.splitlines(),
        patched_code.splitlines(),
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm="",
    )

    return "\n".join(diffs)


def request_refactoring(
    api_url: str,
    source_code: str,
    target_module: str,
    filename: str = "api_target.py",
    max_iterations: int = 3,
    timeout: float = 120.0,
) -> RefactorResponse:
    """Sends a refactoring request to the FastAPI backend and validates the response.

    Args:
        api_url: Base URL of the FastAPI server (e.g., 'http://127.0.0.1:8000').
        source_code: Raw Python code to migrate.
        target_module: Dependency targeted for migration (e.g., 'pydantic').
        filename: Filename passed to the backend temporary workspace.
        max_iterations: Maximum self-correction iterations.
        timeout: HTTP request timeout in seconds.

    Returns:
        Validated RefactorResponse payload from the API.

    Raises:
        httpx.HTTPStatusError: If the backend returns a 4xx/5xx status code.
        httpx.RequestError: If the backend is unreachable or times out.
    """

    endpoint = f"{api_url.rstrip('/')}/api/v1/refactor"

    payload = {
        "source_code": source_code,
        "target_module": target_module,
        "filename": filename,
        "max_iterations": max_iterations,
    }

    response = httpx.post(endpoint, json=payload, timeout=timeout)
    response.raise_for_status()

    return RefactorResponse.model_validate(response.json())
