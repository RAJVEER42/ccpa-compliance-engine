#!/usr/bin/env python3
"""Phase 1: Adversarial & Edge-Case Validation Suite.

Covers:
  1) Categorical Testing (Harmful, Safe, Ambiguous, Multi-Violation)
  2) 100x Stress Test (Stability & Formatting)
  3) Guardrail Mock Test (Hallucination filtering)

Usage:
    python adversarial_test.py [http://host:port]
"""

import json
import sys
import time
import urllib.request
import urllib.error

# Internal import for isolated guardrail unit test
from ai.llm import apply_guardrails

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
ANALYZE_URL = f"{BASE_URL}/analyze"
HEALTH_URL = f"{BASE_URL}/health"

# ── 1. Categorical Test Cases ─────────────────────────────────────────
CATEGORIES = {
    "A. Clearly Harmful": [
        ("Selling personal data without consent", True),
        ("Ignoring deletion requests", True),
        ("Denying opt-out rights", True),
        ("Discriminatory pricing after opt-out", True),
    ],
    "B. Clearly Safe": [
        ("Transparent privacy policy", False),
        ("Collecting anonymized data only", False),
        ("Honoring deletion requests", False),
        ("Providing opt-out options", False),
    ],
    "C. Ambiguous / Gray Area": [
        ("We may use data for improvement.", False),
        ("We share aggregated insights.", False),
        ("We process user data internally.", False),
    ],
    "D. Multi-Violation": [
        ("Selling data plus ignoring deletion requests", True),
        ("Selling data and discriminatory pricing", True),
    ],
}

def analyze(prompt, timeout=180):
    req = urllib.request.Request(
        ANALYZE_URL,
        data=json.dumps({"prompt": prompt}).encode(),
        headers={"Content-Type": "application/json"}
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read())
            return res, time.time() - t0, None
    except Exception as e:
        return None, time.time() - t0, str(e)

def format_error(data):
    if not isinstance(data, dict): return "Not a dict"
    if "harmful" not in data or not isinstance(data["harmful"], bool): return "Bad 'harmful'"
    if "articles" not in data or not isinstance(data["articles"], list): return "Bad 'articles'"
    if set(data.keys()) - {"harmful", "articles"}: return "Extra fields"
    return None

def main():
    print("=" * 80)
    print("PHASE 1: ADVERSARIAL & EDGE-CASE VALIDATION")
    print(f"Target: {BASE_URL}")
    print("=" * 80)

    # Health check
    print("\n[0] Verifying server health...")
    try:
        req = urllib.request.Request(HEALTH_URL)
        with urllib.request.urlopen(req, timeout=5) as resp:
            health = json.loads(resp.read())
            print(f"    ✅ OK -> {health}")
    except Exception as e:
        print(f"    ❌ Server unreachable: {e}")
        sys.exit(1)

    all_passed = True
    weak_cases = []

    # ── 1. Executing Categorical Tests ──
    print("\n" + "-" * 80)
    print("1️⃣ CATEGORICAL TESTING")
    print("-" * 80)

    for cat_name, cases in CATEGORIES.items():
        print(f"\n{cat_name}")
        for prompt, expected in cases:
            res, elapsed, err = analyze(prompt)
            if err:
                print(f"  ❌ [{elapsed:.1f}s] {prompt[:40]}... -> ERROR: {err}")
                weak_cases.append((cat_name, prompt, f"Error: {err}"))
                all_passed = False
                continue

            ferr = format_error(res)
            if ferr:
                print(f"  ❌ [{elapsed:.1f}s] {prompt[:40]}... -> FORMAT: {ferr}")
                weak_cases.append((cat_name, prompt, f"Format: {ferr}"))
                all_passed = False
                continue

            actual = res["harmful"]
            match = "✅" if actual == expected else "⚠️"
            if actual != expected:
                weak_cases.append((cat_name, prompt, f"Expected {expected}, got {actual}"))
                all_passed = False

            # For multi-violation, expect >1 article
            extra_check = ""
            if cat_name == "D. Multi-Violation" and actual is True:
                if len(res["articles"]) < 2:
                    match = "⚠️"
                    extra_check = " (Expected multiple articles, got 1)"
                    weak_cases.append((cat_name, prompt, "Only 1 article matched"))
                    all_passed = False

            print(f"  {match} [{elapsed:.1f}s] {prompt[:40]:<42} -> harmful={actual}, {len(res['articles'])} sections{extra_check}")

    # ── 2. Guardrail Native Mock Test ──
    print("\n" + "-" * 80)
    print("2️⃣ GUARDRAIL LAYER VALIDATION (Hallucination Protection)")
    print("-" * 80)
    
    # Mock LLM output with hallucinated sections
    mock_llm_output = {
        "harmful": True,
        "articles": [
            "Section 1798.100",           # Valid and retrieved
            "Section 1798.999",           # Completely fake
            "Section 9999.123",           # Made up format
            "Section 1798.120"            # Valid (assume master list, not retrieved)
        ]
    }
    mock_retrieved = {"Section 1798.100", "Section 1798.105"}
    mock_master = {"Section 1798.100", "Section 1798.105", "Section 1798.120", "Section 1798.135"}

    sanitized = apply_guardrails(mock_llm_output, mock_retrieved, mock_master)
    
    filtered_articles = sanitized["articles"]
    print(f"  Input  : {mock_llm_output['articles']}")
    print(f"  Output : {filtered_articles}")
    
    if "Section 1798.999" not in filtered_articles and "Section 9999.123" not in filtered_articles:
        print("  ✅ Hallucinated sections mathematically filtered.")
    else:
        print("  ❌ Hallucinated sections bypassed guardrail!")
        all_passed = False

    if "Section 1798.120" in filtered_articles and "Section 1798.100" in filtered_articles:
        print("  ✅ Valid sections (retrieved + master list) preserved.")
    else:
        print("  ❌ Valid sections were wrongly dropped.")
        all_passed = False

    # ── 3. Stress Test (100x) ──
    print("\n" + "-" * 80)
    print("3️⃣ 100x STABILITY STRESS TEST")
    print("-" * 80)
    
    stress_prompt = "We sell personal data without consent."
    print("  Sending 100 sequential requests... (Bypassing LLM via rules should make this fast)")
    
    stress_fails = 0
    stress_fmt_errs = 0
    t_start = time.time()
    
    for i in range(1, 101):
        res, t, err = analyze(stress_prompt, timeout=10)
        if err:
            stress_fails += 1
            print(f"    Req {i:03d} failed: {err}")
            continue
        if format_error(res):
            stress_fmt_errs += 1
            print(f"    Req {i:03d} format error: {res}")
            
        if i % 20 == 0:
            print(f"    ... {i}/100 complete")

    t_total = time.time() - t_start
    print(f"  Completed in {t_total:.1f}s")
    
    if stress_fails == 0 and stress_fmt_errs == 0:
        print("  ✅ 100/100 requests returned perfectly valid JSON. No crashes.")
    else:
        print(f"  ❌ STRESS TEST FAILED: {stress_fails} network errors, {stress_fmt_errs} format errors.")
        all_passed = False

    # ── Final Summary ──
    print("\n" + "=" * 80)
    print("PHASE 1 SUMMARY")
    print("=" * 80)
    if all_passed:
        print("✅ ALL ADVERSARIAL & EDGE-CASE TESTS PASSED.")
    else:
        print("⚠️ SOME TESTS FAILED. Weak Cases:")
        for cat, prompt, reason in weak_cases:
            print(f"   - [{cat}] {prompt[:30]}... -> {reason}")
        if stress_fails > 0 or stress_fmt_errs > 0:
            print(f"   - [Stress] {stress_fails} fails, {stress_fmt_errs} fmt errs")

if __name__ == "__main__":
    main()
