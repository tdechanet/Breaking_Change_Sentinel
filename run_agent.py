import os
from pathlib import Path

from dotenv import load_dotenv

from breaking_change_sentinel.agent.graph import build_graph
from breaking_change_sentinel.agent.state import create_initial_state
from breaking_change_sentinel.rag.vector_store import MigrationVectorStore

load_dotenv()


def main():
    test_file = Path("target_code.py")
    test_file.write_text("""
from pydantic import BaseModel, validator

class User(BaseModel):
    name: str

    @validator('name')
    def name_must_be_capitalized(cls, v):
        return v.capitalize()
""")

    vector_store = MigrationVectorStore(
        path=os.getenv("QDRANT_STORAGE_PATH", "data/qdrant_storage")
    )

    vector_store.client.close()

    print("🚀 Démarrage de l'Agent...")
    app = build_graph()

    initial_state = create_initial_state(
        file_path=test_file, source_code=test_file.read_text(), target_module="pydantic"
    )

    final_state = dict(initial_state)
    for event in app.stream(initial_state):
        for node_name, update in event.items():
            print(
                f"➡️ {node_name} | iter={update.get('iteration')} | passed={update.get('test_passed')}"
            )
            final_state.update(update)

    print("\n✅ Exécution terminée !")
    print("-" * 40)
    print("Code original :\n", initial_state["source_code"].strip())
    print("-" * 40)
    # Debugging de l'état interne
    print("🔍 Usages extraits (AST) :", final_state.get("extracted_usages"))
    print("🔍 Problèmes confirmés (RAG) :", final_state.get("detected_issues"))
    print("🔍 Règles récupérées :", final_state.get("retrieved_rules"))
    print("-" * 40)
    print("Code patché par l'IA :\n", final_state["patched_code"].strip())
    print("-" * 40)
    print("Tests passés :", final_state["test_passed"])
    print("Output Pytest :\n", final_state["test_output"])

    if test_file.exists():
        test_file.unlink()


if __name__ == "__main__":
    main()
