"""Streamlit web interface for Breaking Change Sentinel."""

import os

import httpx
import streamlit as st

from breaking_change_sentinel.ui.client import (
    PRESET_EXAMPLES,
    generate_unified_diff,
    request_refactoring,
)

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


def main() -> None:
    """Renders the Breaking Change Sentinel interactive web dashboard."""
    st.set_page_config(
        page_title="Breaking Change Sentinel",
        page_icon="🛡️",
        layout="wide",
    )

    st.title("🛡️ Breaking Change Sentinel")
    st.caption(
        "Autonomous AI agent for migrating deprecated Python code "
        "(AST + Hybrid RAG + Self-Correction)."
    )

    with st.sidebar:
        st.header("Configuration")
        preset_names = list(PRESET_EXAMPLES.keys())
        selected_preset = st.selectbox("Load example", options=preset_names, index=0)
        target_module = st.text_input("Target module", value="pydantic")
        max_iterations = st.slider("Max self-correction iterations", 1, 5, 3)

    default_code = PRESET_EXAMPLES[selected_preset] if selected_preset else ""
    source_code = st.text_area(
        "Deprecated Python Code",
        value=default_code,
        height=260,
        key=f"source_code_{selected_preset}",
    )

    if not st.button("Refactor & Validate", type="primary"):
        return

    if not source_code.strip():
        st.warning("Please provide Python source code before running the agent.")
        return

    with st.spinner("Analyzing AST, querying Qdrant RAG, and validating patch..."):
        try:
            result = request_refactoring(
                api_url=API_BASE_URL,
                source_code=source_code,
                target_module=target_module,
                max_iterations=max_iterations,
            )
        except httpx.HTTPStatusError as exc:
            st.error(
                f"API returned HTTP {exc.response.status_code}: {exc.response.text}"
            )
            return
        except httpx.RequestError as exc:
            st.error(
                f"Could not reach backend API at {API_BASE_URL}. "
                f"Make sure FastAPI is running. ({exc})"
            )
            return

    col_status, col_iter = st.columns(2)
    col_status.metric(
        "Pytest Validation",
        "Passed" if result.test_passed else "Failed",
    )
    col_iter.metric("Iterations", result.iterations)

    tab_diff, tab_code, tab_tests = st.tabs(
        ["Unified Diff", "Patched Code", "Pytest Output"]
    )

    with tab_diff:
        diff = generate_unified_diff(source_code, result.patched_code)
        if not diff:
            st.info("No changes required.")
        else:
            st.code(diff, language="diff")

    with tab_code:
        st.code(result.patched_code, language="python")

    with tab_tests:
        st.code(result.test_output, language="text")


if __name__ == "__main__":
    main()
