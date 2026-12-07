"""
Execution nodes for the LangGraph code migration agent.
"""

import ast
import logging
import os
import shlex
import shutil
import subprocess
from typing import Any, cast

from litellm import completion

from breaking_change_sentinel.agent.state import AgentState
from breaking_change_sentinel.parser.ast_parser import parse_code_for_deprecations
from breaking_change_sentinel.rag.vector_store import MigrationVectorStore

logger = logging.getLogger(__name__)


def analyze_ast_node(state: AgentState) -> dict[str, Any]:
    """
    Parses the target source code via AST and identifies deprecated Pydantic constructs.

    Args:
        state: Current graph state containing the source code.

    Returns:
        Partial state update dictionary containing 'extracted_usages'.
    """

    source_code = state["source_code"]

    try:
        ast.parse(source_code)
    except SyntaxError as e:
        return {"extracted_usages": [{"type": "syntax_error", "message": str(e)}]}

    extracted_usages = parse_code_for_deprecations(source_code, state["target_module"])

    formatted_issues = []

    for imp in extracted_usages.get("imports", []):
        formatted_issues.append({"type": "deprecated_import", "name": imp})

    for dec in extracted_usages.get("decorators", []):
        formatted_issues.append(
            {"type": dec["name"], "name": dec["name"], "line": dec["line"]}
        )

    return {"extracted_usages": formatted_issues}


def retrieve_documentation_node(state: AgentState) -> dict[str, Any]:
    """
    Queries the vector store for each detected issue to retrieve migration rules.

    Args:
        state: Current graph state containing 'extracted_usages' and 'target_module'.

    Returns:
        Partial state update dictionary containing 'retrieved_rules'.
    """
    extracted_usages = state.get("extracted_usages", [])
    if not extracted_usages:
        logger.info("No usages extracted. Skipping documentation retrieval.")
        return {"retrieved_rules": []}

    target_module = state.get("target_module", "")

    storage_path = os.getenv("QDRANT_STORAGE_PATH", "data/qdrant_storage")

    detected_issues: list[dict[str, Any]] = []
    retrieved_rules_dict: dict[str, dict[str, Any]] = {}

    with MigrationVectorStore(path=storage_path) as vector_store:
        for usage in extracted_usages:
            deprecation_search = vector_store.search(
                f"{target_module}: {usage['name']} migration deprecation"
            )

            if deprecation_search:
                detected_issues.append(usage)
                for result in deprecation_search:
                    content = result["content"]
                    retrieved_rules_dict[content] = {
                        "content": content,
                        "source": result["metadata"]["source_file"],
                    }

        return {
            "detected_issues": detected_issues,
            "retrieved_rules": list(retrieved_rules_dict.values()),
        }


def generate_patch_node(state: AgentState) -> dict[str, Any]:
    """
    Generates refactored code using an LLM based on detected issues and RAG rules.

    Args:
        state: Current graph state containing source code, issues, and rules.

    Returns:
        Partial state update dictionary containing 'patched_code'.
    """
    detected_issues = state["detected_issues"]
    source_code = state["source_code"]
    iteration_number = state["iteration"] + 1

    if not detected_issues:
        logger.info("No issues to patch. Keeping original code.")
        return {"patched_code": source_code}

    retrieved_rules = state["retrieved_rules"]

    SYSTEM_PROMPT = """
        You're job is to update potentially deprecated code using the provided documentation.
        YOU SHOULD STRICTLY RETURN READY TO USE PYTHON CODE WITH NO FORMATING OR TEXT FOR THE USER.
    """

    USER_PROMPT = f"""
        {source_code},
        {detected_issues},
        {retrieved_rules}
    """

    response = cast(
        Any,
        completion(
            model=os.getenv("LLM_MODEL", "gemini/gemini-3.8-flash"),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": USER_PROMPT},
            ],
        ),
    )

    txt_gen = response.choices[0].message.content
    txt_clean = txt_gen.replace("```python\n", "").replace("```", "")

    return {"patched_code": txt_clean, "iteration": iteration_number}


def validate_patch_node(state: AgentState) -> dict[str, Any]:
    """
    Writes the patched code to disk, runs pytest, and captures the results.
    Restores the original file immediately after testing.
    """
    patched_code = state["patched_code"]
    file_path = state["file_path"]
    source_code = state["source_code"]

    if not patched_code or patched_code == source_code:
        logger.info("No patch generated or identical to source. Bypassing tests.")
        return {"test_output": "No changes made.", "test_passed": True}

    backup_path = file_path.with_suffix(".bak")

    shutil.copy(file_path, backup_path)

    try:
        file_path.write_text(patched_code)
        command = shlex.split(state.get("test_command", "pytest"))
        result = subprocess.run(command, capture_output=True, text=True, check=False)

        test_passed = result.returncode == 0
        output = result.stdout + "\n" + result.stderr
    finally:
        shutil.move(backup_path, file_path)

    return {"test_output": output, "test_passed": test_passed}
