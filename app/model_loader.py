"""Model loader module.

Loads all AI resources once at application startup:
  - CCPA semantic retriever (sentence-transformers + FAISS index)
  - Llama 3 8B language model (llama-cpp-python)
  - Master set of valid CCPA section keys (for guardrail filtering)
"""

import json
import os

from ai.llm import load_llm
from ai.retrieval import CCPARetriever

# Path to the master CCPA sections JSON (for guardrail validation)
_SECTIONS_PATH = os.path.join(
    os.path.dirname(__file__), "..", "ai", "ccpa_sections.json"
)


def load_model() -> dict:
    """Load and return all AI resources.

    Returns a dict containing:
      - ``retriever``: :class:`CCPARetriever` instance
      - ``llm``: loaded Llama model instance
      - ``valid_sections``: ``set[str]`` of all section keys from JSON

    This function should be called **once** at application startup via
    the FastAPI lifespan handler.
    """
    print("=" * 60)
    print("🚀 Loading AI resources (this may take a moment)...")
    print("=" * 60)

    # 1 — Load CCPA retriever (sentence-transformers + FAISS)
    retriever = CCPARetriever()

    # 2 — Load Llama LLM
    llm = load_llm()

    # 3 — Load master section keys for guardrail validation
    with open(_SECTIONS_PATH, "r", encoding="utf-8") as f:
        valid_sections: set[str] = set(json.load(f).keys())
    print(f"📋 Loaded {len(valid_sections)} valid section keys for guardrail.")

    print("=" * 60)
    print("✅ All AI resources loaded successfully.")
    print("=" * 60)

    return {
        "retriever": retriever,
        "llm": llm,
        "valid_sections": valid_sections,
    }
