"""CCPA Semantic Retrieval System.

Embeds all CCPA statute sections using sentence-transformers and indexes
them with FAISS for fast, semantic top-k retrieval.

Usage (as library):
    from ai.retrieval import CCPARetriever
    retriever = CCPARetriever()
    results = retriever.retrieve_sections("your query here", top_k=5)
"""

import json
import os

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
_SECTIONS_PATH = os.path.join(os.path.dirname(__file__), "ccpa_sections.json")
_MODEL_NAME = "all-MiniLM-L6-v2"


# ---------------------------------------------------------------------------
# Retriever class — encapsulates embedding, indexing, and querying
# ---------------------------------------------------------------------------
class CCPARetriever:
    """Precomputes normalised embeddings for every CCPA section, stores them
    in a FAISS inner-product index, and exposes a ``retrieve_sections``
    method for semantic search.

    All heavy work (model load, embedding, index build) is done once in
    ``__init__``.  Per-request cost is a single query embedding + FAISS
    search.
    """

    def __init__(
        self,
        sections_path: str = _SECTIONS_PATH,
        model_name: str = _MODEL_NAME,
    ) -> None:
        # Step 1 — Load the JSON mapping of section titles → legal text
        print("📄 Loading CCPA sections...")
        with open(sections_path, "r", encoding="utf-8") as f:
            self.sections: dict[str, str] = json.load(f)

        # Maintain an ordered mapping so FAISS index positions correspond
        # to section names deterministically.
        self.section_names: list[str] = list(self.sections.keys())
        self.section_texts: list[str] = list(self.sections.values())
        print(f"   Loaded {len(self.section_names)} sections")

        # Step 2 — Load the sentence-transformer model
        print(f"🤖 Loading embedding model ({model_name})...")
        self.model = SentenceTransformer(model_name)

        # Step 3 — Compute embeddings for all sections (done once)
        print("🔢 Computing section embeddings...")
        self.embeddings = self._embed_sections()

        # Step 4 — Build the FAISS index
        print("📊 Building FAISS index...")
        self.index = self._build_index()

        print("✅ Retriever ready.\n")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _embed_sections(self) -> np.ndarray:
        """Encode every section's text into a dense L2-normalised vector."""
        embeddings = self.model.encode(
            self.section_texts,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return embeddings.astype(np.float32)

    def _build_index(self) -> faiss.IndexFlatIP:
        """Create a FAISS flat inner-product index.

        Because vectors are L2-normalised, inner product == cosine similarity.
        """
        dim = self.embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(self.embeddings)
        return index

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def retrieve_sections(
        self, query: str, top_k: int = 5
    ) -> list[tuple[str, str]]:
        """Retrieve the *top_k* most semantically relevant CCPA sections
        for the given natural-language query.

        Parameters
        ----------
        query : str
            A plain-English question or statement describing a compliance
            scenario.
        top_k : int, optional
            Number of sections to return (default 5).

        Returns
        -------
        list[tuple[str, str]]
            Ordered list of ``(section_name, full_section_text)`` tuples,
            most relevant first.
        """
        query_vec = self.model.encode(
            [query],
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype(np.float32)

        scores, indices = self.index.search(query_vec, top_k)

        results: list[tuple[str, str]] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx == -1:
                continue  # FAISS returns -1 when fewer than top_k results
            name = self.section_names[idx]
            text = self.section_texts[idx]
            results.append((name, text))

        return results
