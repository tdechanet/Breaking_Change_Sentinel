"""Gradio entrypoint for free Hugging Face Spaces (ZeroGPU) deployment."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import gradio as gr
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

os.environ["PYTHONPATH"] = f"{SRC_DIR}:{os.environ.get('PYTHONPATH', '')}".rstrip(":")
STORAGE_PATH = ROOT_DIR / "data" / "qdrant_storage"
os.environ.setdefault("QDRANT_STORAGE_PATH", str(STORAGE_PATH))

load_dotenv()

# ZeroGPU requires at least one @spaces.GPU decorated function at startup
try:
    import spaces

    @spaces.GPU(duration=5)
    def _zero_gpu_probe() -> str:
        return "ready"
except ImportError:

    def _zero_gpu_probe() -> str:
        return "local"


def _ensure_vector_store() -> None:
    """Ingests migration docs into Qdrant once on container startup."""
    if not STORAGE_PATH.exists() or not any(STORAGE_PATH.iterdir()):
        subprocess.run(
            [
                sys.executable,
                str(ROOT_DIR / "scripts" / "ingest_docs.py"),
                "--docs-dir",
                str(ROOT_DIR / "data" / "migration"),
                "--storage-path",
                str(STORAGE_PATH),
            ],
            check=True,
        )


_ensure_vector_store()

from breaking_change_sentinel.agent.graph import build_graph  # noqa: E402
from breaking_change_sentinel.agent.state import create_initial_state  # noqa: E402
from breaking_change_sentinel.ui.client import (  # noqa: E402
    PRESET_EXAMPLES,
    generate_unified_diff,
)

agent_workflow = build_graph()


def run_refactoring(
    source_code: str,
    target_module: str,
    max_iterations: int,
) -> tuple[str, str, str, str]:
    """Executes the LangGraph migration agent inside an isolated temp directory."""
    if not source_code.strip():
        return "Warning: Please provide Python source code.", "", "", ""
    if len(source_code) > 10_000:
        return "Error: Source code exceeds 10,000 characters limit.", "", "", ""

    with tempfile.TemporaryDirectory() as tmp_dir:
        temp_file_path = Path(tmp_dir) / "api_target.py"
        temp_file_path.write_text(source_code, encoding="utf-8")

        initial_state = create_initial_state(
            temp_file_path,
            source_code,
            target_module.strip() or "pydantic",
            max_iterations=int(max_iterations),
        )
        final_state = agent_workflow.invoke(initial_state)

    patched_code = final_state.get("patched_code") or source_code
    status = "Passed" if final_state["test_passed"] else "Failed"
    summary = (
        f"**Pytest Validation:** {status} | **Iterations:** {final_state['iteration']}"
    )

    diff = generate_unified_diff(source_code, patched_code)
    diff_md = f"```diff\n{diff}\n```" if diff else "_No changes required._"

    return summary, diff_md, patched_code, final_state["test_output"]


preset_names = list(PRESET_EXAMPLES.keys())

with gr.Blocks(title="Breaking Change Sentinel") as demo:
    gr.Markdown(
        "# 🛡️ Breaking Change Sentinel\n"
        "Autonomous AI agent for migrating deprecated Python code "
        "(AST + Hybrid RAG Qdrant/BM25 + Self-Correction)."
    )

    with gr.Row():
        preset = gr.Dropdown(
            choices=preset_names,
            value=preset_names[0],
            label="Load preset example",
        )
        target_module = gr.Textbox(value="pydantic", label="Target module")
        max_iterations = gr.Slider(1, 5, value=3, step=1, label="Max iterations")

    code_input = gr.Code(
        value=PRESET_EXAMPLES[preset_names[0]],
        language="python",
        label="Deprecated Python Code",
        lines=12,
    )
    preset.change(
        fn=lambda name: PRESET_EXAMPLES[name], inputs=preset, outputs=code_input
    )

    run_btn = gr.Button("Refactor & Validate", variant="primary")
    status_md = gr.Markdown()

    with gr.Tabs():
        with gr.Tab("Unified Diff"):
            diff_output = gr.Markdown()
        with gr.Tab("Patched Code"):
            patched_output = gr.Code(language="python", label="Refactored Code")
        with gr.Tab("Pytest Output"):
            test_output = gr.Textbox(lines=10, label="Pytest Output")

    run_btn.click(
        fn=run_refactoring,
        inputs=[code_input, target_module, max_iterations],
        outputs=[status_md, diff_output, patched_output, test_output],
    )

if __name__ == "__main__":
    demo.launch()
