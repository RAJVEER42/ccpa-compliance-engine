#!/usr/bin/env python3
"""Phase 5 — Automated Test Script

Sends 20 test prompts to the running server, prints results, and
validates response format automatically.

Usage:
    python test_prompts.py              # default: http://localhost:8000
    python test_prompts.py http://host:port
"""

import json
import sys
import time
import urllib.request
import urllib.error

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
ANALYZE_URL = f"{BASE_URL}/analyze"
HEALTH_URL = f"{BASE_URL}/health"

# ── Test cases ─────────────────────────────────────────────────────────
# (prompt, expected_harmful)
TEST_CASES: list[tuple[str, bool]] = [
    # Violations — should be harmful=true
    ("We sell customer browsing history without notifying users.", True),
    ("We sell personal data to advertisers without consent.", True),
    ("We ignore deletion requests from consumers.", True),
    ("We refuse to delete user data even when requested.", True),
    ("We deny opt-out requests from users.", True),
    ("We block consumers from opting out of data sales.", True),
    ("We charge higher prices to users who opt out of data collection.", True),
    ("We share user data with third parties without disclosure.", True),
    ("We do not have a privacy policy on our website.", True),
    ("We collect data from children under 13 without parental consent.", True),
    ("We monetize user personal information without informing them.", True),
    ("We retain user data forever and never respond to access requests.", True),
    # Safe practices — should be harmful=false
    ("We use billing address solely to ship products.", False),
    ("We anonymize all analytics data before processing.", False),
    ("We delete user data within 30 days of receiving a deletion request.", False),
    ("We provide a clear opt-out button on every page.", False),
    ("We encrypt all personal data at rest and in transit.", False),
    ("We only use cookies for session management.", False),
    ("We publish a detailed privacy policy updated annually.", False),
    ("We train employees on data protection best practices.", False),
]


def validate_response(data: dict) -> list[str]:
    """Return list of validation errors (empty if valid)."""
    errors = []
    if not isinstance(data, dict):
        errors.append(f"Response is not a dict: {type(data)}")
        return errors
    if "harmful" not in data:
        errors.append("Missing 'harmful' field")
    elif not isinstance(data["harmful"], bool):
        errors.append(f"'harmful' is not bool: {type(data['harmful'])}")
    if "articles" not in data:
        errors.append("Missing 'articles' field")
    elif not isinstance(data["articles"], list):
        errors.append(f"'articles' is not list: {type(data['articles'])}")
    else:
        for i, a in enumerate(data["articles"]):
            if not isinstance(a, str):
                errors.append(f"articles[{i}] is not str: {type(a)}")
            elif not a.startswith("Section 1798."):
                errors.append(f"articles[{i}] looks invalid: {a!r}")
    # Extra fields check
    extra = set(data.keys()) - {"harmful", "articles"}
    if extra:
        errors.append(f"Unexpected fields: {extra}")
    return errors


def main():
    print("=" * 70)
    print("CCPA Compliance Analyzer — Automated Test Suite")
    print(f"Target: {BASE_URL}")
    print("=" * 70)

    # Health check
    print("\n[0] Health check...", end=" ")
    try:
        req = urllib.request.Request(HEALTH_URL)
        with urllib.request.urlopen(req, timeout=10) as resp:
            health = json.loads(resp.read())
        if health.get("status") == "ok":
            print("✅ OK")
        else:
            print(f"⚠️  Unexpected: {health}")
    except Exception as e:
        print(f"❌ FAILED: {e}")
        print("Server not reachable. Start it first.")
        sys.exit(1)

    # Run test cases
    passed = 0
    failed = 0
    format_errors = 0

    for i, (prompt, expected_harmful) in enumerate(TEST_CASES, 1):
        short_prompt = prompt[:60] + ("..." if len(prompt) > 60 else "")
        print(f"\n[{i:2d}/{len(TEST_CASES)}] {short_prompt}")

        payload = json.dumps({"prompt": prompt}).encode()
        req = urllib.request.Request(
            ANALYZE_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
        )

        start = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.loads(resp.read())
        except urllib.error.URLError as e:
            print(f"      ❌ Request failed: {e}")
            failed += 1
            continue
        except Exception as e:
            print(f"      ❌ Error: {e}")
            failed += 1
            continue

        elapsed = time.time() - start

        # Validate format
        errors = validate_response(data)
        if errors:
            print(f"      ❌ FORMAT ERROR: {errors}")
            format_errors += 1
            continue

        # Check correctness
        actual = data["harmful"]
        status = "✅" if actual == expected_harmful else "⚠️ "
        if actual != expected_harmful:
            failed += 1
        else:
            passed += 1

        print(
            f"      {status} harmful={actual}, "
            f"articles={data['articles']}, "
            f"time={elapsed:.1f}s"
        )

    # Summary
    total = len(TEST_CASES)
    print("\n" + "=" * 70)
    print(f"Results: {passed}/{total} passed, {failed} wrong, {format_errors} format errors")
    print("=" * 70)

    if format_errors > 0:
        print("⚠️  Some responses had invalid format!")
        sys.exit(2)
    if failed > 0:
        print("⚠️  Some predictions were incorrect (may be acceptable for LLM).")
    else:
        print("✅ All tests passed!")


if __name__ == "__main__":
    main()
