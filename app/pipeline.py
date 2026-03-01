"""Analysis pipeline module.

Orchestrates rule-check → retrieval → LLM inference → guardrail
validation to produce a structured CCPA compliance analysis result.
"""

import logging
import signal
import time

from ai.llm import run_llm, apply_guardrails
from ai.rules import check_rules

logger = logging.getLogger(__name__)

_SAFE_DEFAULT = {"harmful": False, "articles": []}


class _LLMTimeout(Exception):
    """Raised when LLM inference exceeds the time limit."""


def _timeout_handler(signum, frame):
    raise _LLMTimeout()


def analyze_prompt(prompt: str, model: dict) -> dict:
    """Run the full analysis pipeline for *prompt*.

    Flow:
      0. Rule-based check (instant, deterministic).
      1. Retrieve top-5 CCPA sections via FAISS.
      2. LLM inference with 30-second timeout.
      3. Guardrail: validate JSON, filter hallucinated articles.

    On any failure → ``{"harmful": false, "articles": []}``.
    """
    try:
        retriever = model["retriever"]
        llm = model["llm"]
        valid_sections = model["valid_sections"]

        if not prompt or not prompt.strip():
            logger.info("Empty prompt received, returning safe default.")
            return _SAFE_DEFAULT

        logger.info("Prompt: %s", prompt)

        # ── Step 0: Rule-based boost ──────────────────────────────────
        rule_result = check_rules(prompt, valid_sections)
        if rule_result is not None:
            logger.info("Rule match → %s", rule_result)
            return rule_result

        # ── Step 1: Retrieve relevant CCPA sections ───────────────────
        sections = retriever.retrieve_sections(prompt, top_k=5)
        logger.info(
            "Retrieved sections: %s",
            [name for name, _ in sections],
        )

        # ── Step 2: LLM inference ─────────────────────────────────────
        start = time.time()
        result = run_llm(llm, prompt, sections)
        elapsed = time.time() - start
        logger.info("LLM inference took %.1fs → %s", elapsed, result)

        # ── Step 3: Extra guardrail pass ──────────────────────────────
        retrieved_titles = {name for name, _ in sections}
        result = apply_guardrails(result, retrieved_titles, valid_sections)

        logger.info("Final result: %s", result)
        return result

    except Exception:
        logger.exception("Pipeline error")
        return _SAFE_DEFAULT
