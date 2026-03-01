"""CCPA Constrained Legal Reasoning — LLM Module.

Uses a local Llama 3 8B (GGUF) model via llama-cpp-python to analyse
business practices against retrieved CCPA statute sections.

The model is loaded once at startup and reused across all requests.
"""

import json
import os
import re

from llama_cpp import Llama

from app.config import MODEL_PATH




# ---------------------------------------------------------------------------
# Model loader
# ---------------------------------------------------------------------------
def load_llm(model_path: str = MODEL_PATH) -> Llama:
    """Load and return the Llama model.  Call once at startup.

    Parameters
    ----------
    model_path : str
        Path to the ``.gguf`` model file.

    Returns
    -------
    Llama
        A ready-to-use Llama instance.
    """
    print(f"🧠 Loading Llama model from {model_path}...")
    llm = Llama(
        model_path=model_path,
        n_ctx=4096,
        n_threads=os.cpu_count() or 4,
        verbose=False,
    )
    print("✅ Llama model loaded.")
    return llm


# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------
_PROMPT_TEMPLATE = """[INST]
You are a CCPA compliance analyst. You will be given a business practice and relevant CCPA sections.

STRICT RULES:
- ONLY use the sections provided below. Do NOT invent section numbers.
- If the practice violates any provided section, set "harmful" to true and list the violated section titles in "articles".
- If you are unsure or the practice does not clearly violate any section, set "harmful" to false.
- Output ONLY valid JSON. No explanations, no extra text.

OUTPUT FORMAT (nothing else):
{{"harmful": true/false, "articles": ["Section 1798.xxx", ...]}}

BUSINESS PRACTICE:
{prompt}

RELEVANT CCPA SECTIONS:
{legal_context}

Respond with ONLY the JSON object.
[/INST]
"""


# ---------------------------------------------------------------------------
# Core LLM call
# ---------------------------------------------------------------------------
def run_llm(
    llm: Llama,
    prompt: str,
    sections: list[tuple[str, str]],
) -> dict:
    """Run constrained LLM inference and return a validated result.

    Steps:
      1. Build instruction prompt from sections.
      2. Call the LLM with constrained decoding.
      3. Parse and validate the JSON output.
      4. **Guardrail**: filter articles to only those actually retrieved.

    Parameters
    ----------
    llm : Llama
        The loaded Llama model instance.
    prompt : str
        A plain-English description of a business practice.
    sections : list[tuple[str, str]]
        Retrieved ``(section_name, section_text)`` tuples.

    Returns
    -------
    dict
        ``{"harmful": bool, "articles": list[str]}``
    """
    # Collect valid section titles for guardrail filtering
    valid_titles = {name for name, _ in sections}

    # Build legal context block (truncate long sections to stay in context)
    context_parts: list[str] = []
    for name, text in sections:
        truncated = text[:2000] if len(text) > 2000 else text
        context_parts.append(f"### {name}\n{truncated}")

    legal_context = "\n\n".join(context_parts)

    # Build the full instruction prompt
    instruction = _PROMPT_TEMPLATE.format(
        prompt=prompt,
        legal_context=legal_context,
    )

    # ── Call the model ────────────────────────────────────────────────
    try:
        response = llm(
            instruction,
            max_tokens=300,
            temperature=0.1,
            stop=["}"],         # stop right after the closing brace
            echo=False,
        )
        raw_output = response["choices"][0]["text"].strip() + "}"
    except Exception:
        return _safe_default()

    # ── Parse JSON ────────────────────────────────────────────────────
    try:
        match = re.search(r"\{.*\}", raw_output, re.DOTALL)
        if not match:
            return _safe_default()
        result = json.loads(match.group())
    except (json.JSONDecodeError, ValueError):
        return _safe_default()

    # ── Guardrail: validate & filter ──────────────────────────────────
    return apply_guardrails(result, valid_titles)


# ---------------------------------------------------------------------------
# Guardrail helpers
# ---------------------------------------------------------------------------
def _safe_default() -> dict:
    """Return a safe fallback when anything goes wrong."""
    return {"harmful": False, "articles": []}


def apply_guardrails(
    result: dict,
    valid_titles: set[str],
    all_section_keys: set[str] | None = None,
) -> dict:
    """Validate and sanitise LLM output.

    1. Normalise types.
    2. Filter articles — keep only those present in retrieved sections
       OR in the master ``ccpa_sections.json`` key set.
    3. If no articles survive filtering → ``harmful`` must be ``False``.

    Parameters
    ----------
    result : dict
        Raw parsed LLM output.
    valid_titles : set[str]
        Section titles that were actually retrieved for this query.
    all_section_keys : set[str] | None
        Optional full set of section keys from ``ccpa_sections.json``.
        If provided, articles matching *any* real section are kept.
    """
    harmful = bool(result.get("harmful", False))
    articles = result.get("articles", [])

    if not isinstance(articles, list):
        articles = []

    # Build the allowlist: retrieved titles + optionally all real sections
    allowed = set(valid_titles)
    if all_section_keys:
        allowed |= all_section_keys

    # Filter articles — keep only those matching a real section
    filtered_articles: list[str] = []
    for article in articles:
        if not isinstance(article, str):
            continue
        for title in allowed:
            if title in article or article in title:
                if title not in filtered_articles:
                    filtered_articles.append(title)

    # If nothing survived filtering, default to safe
    if not filtered_articles:
        return _safe_default()

    return {"harmful": harmful, "articles": filtered_articles}
