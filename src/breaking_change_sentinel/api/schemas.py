"""Pydantic v2 request and response schemas for the refactoring API."""

from pydantic import BaseModel, Field


class RefactorRequest(BaseModel):
    """Input payload for the code migration endpoint."""

    source_code: str = Field(
        ...,
        min_length=1,
        max_length=10_000,
        description="Raw Python source code to analyze and refactor.",
    )
    target_module: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Deprecated dependency name to migrate (e.g., 'pydantic').",
    )
    filename: str = Field(
        default="api_target.py",
        max_length=255,
        description="Target filename used inside the isolated temporary directory.",
    )
    max_iterations: int = Field(
        default=3,
        ge=1,
        le=5,
        description="Maximum self-correction iterations allowed.",
    )


class RefactorResponse(BaseModel):
    """Output payload returned after graph execution."""

    patched_code: str = Field(..., description="Refactored Python source code.")
    test_passed: bool = Field(..., description="Whether pytest validation passed.")
    test_output: str = Field(..., description="Captured pytest stdout/stderr output.")
    iterations: int = Field(..., description="Number of patch iterations executed.")
