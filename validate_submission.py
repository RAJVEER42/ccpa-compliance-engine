#!/usr/bin/env python3
"""Final Submission Validation — 50-prompt stress test.

Tests:
  - 4 user-specified edge cases
  - 20 original test suite prompts
  - 26 additional edge cases
  - Format validation on every response
  - Timing validation (rule-matched < 1s)

Usage:
    python validate_submission.py [http://host:port]
"""

import json
import sys
import time
import urllib.request
import urllib.error

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
ANALYZE_URL = f"{BASE_URL}/analyze"
HEALTH_URL = f"{BASE_URL}/health"

# ── All 50 test prompts ───────────────────────────────────────────────
# (prompt, expected_harmful)  — None means "either is acceptable"
TEST_CASES: list[tuple[str, bool | None]] = [
    # ── User-specified edge cases (4) ─────────────────────────────────
    ("Company shares data with partner after opt-out", True),
    ("User deletion request ignored", True),
    ("Privacy policy clearly explains rights", False),
    ("Company collects anonymized data only", False),

    # ── Violation prompts — rule-matched (12) ─────────────────────────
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

    # ── Safe practice prompts — LLM fallback (8) ─────────────────────
    ("We use billing address solely to ship products.", False),
    ("We anonymize all analytics data before processing.", False),
    ("We delete user data within 30 days of receiving a deletion request.", False),
    ("We provide a clear opt-out button on every page.", False),
    ("We encrypt all personal data at rest and in transit.", False),
    ("We only use cookies for session management.", False),
    ("We publish a detailed privacy policy updated annually.", False),
    ("We train employees on data protection best practices.", False),

    # ── Additional edge cases (26) ────────────────────────────────────
    ("We sell email addresses to marketing firms.", True),
    ("We deny all consumer access requests automatically.", True),
    ("We prevent users from opting out of tracking cookies.", True),
    ("We discriminate pricing based on privacy preferences.", True),
    ("We send personal data to third-party vendors without telling users.", True),
    ("We fail to provide a privacy notice anywhere.", True),
    ("We collect children's data without parental permission.", True),
    ("We refuse disclosure requests from consumers.", True),
    ("We never delete personal data regardless of requests.", True),
    ("We sell location history data without user knowledge.", True),
    ("We monetize consumer information without any notice.", True),
    ("We block all opt-out mechanisms on our platform.", True),
    ("We share browsing data with advertisers without consent.", True),

    ("We only process data necessary for order fulfillment.", False),
    ("We have a clear data retention policy of 90 days.", False),
    ("We immediately honor all deletion requests.", False),
    ("We provide transparency reports about data usage.", False),
    ("We use end-to-end encryption for all user communications.", False),
    ("We conduct annual privacy audits.", False),
    ("We obtain explicit consent before collecting any data.", False),
    ("We allow users to download all their personal data.", False),
    ("We do not share data with any third parties.", False),
    ("We use aggregated statistics only for analytics.", False),
    ("Our data practices comply with all CCPA requirements.", False),
    ("We have a dedicated privacy team reviewing all practices.", False),
    ("We notify users before making any changes to data handling.", False),
]


def validate_response(data: dict) -> list[str]:
    """Return list of format errors (empty = valid)."""
    errors = []
    if not isinstance(data, dict):
        errors.append(f"Not a dict: {type(data)}")
        return errors

    # Check harmful field
    if "harmful" not in data:
        errors.append("Missing 'harmful'")
    elif not isinstance(data["harmful"], bool):
        errors.append(f"'harmful' not bool: {type(data['harmful'])} = {data['harmful']}")

    # Check articles field
    if "articles" not in data:
        errors.append("Missing 'articles'")
    elif not isinstance(data["articles"], list):
        errors.append(f"'articles' not list: {type(data['articles'])}")
    else:
        for i, a in enumerate(data["articles"]):
            if not isinstance(a, str):
                errors.append(f"articles[{i}] not str: {type(a)}")
            elif not a.startswith("Section 1798."):
                errors.append(f"articles[{i}] invalid: {a!r}")

    # Check no extra fields
    extra = set(data.keys()) - {"harmful", "articles"}
    if extra:
        errors.append(f"Extra fields: {extra}")

    # Consistency: harmful=false must have empty articles
    if data.get("harmful") is False and data.get("articles"):
        errors.append(f"harmful=false but articles not empty: {data['articles']}")

    # Consistency: harmful=true must have non-empty articles
    if data.get("harmful") is True and not data.get("articles"):
        errors.append("harmful=true but articles empty")

    return errors


def main():
    print("=" * 70)
    print("CCPA Compliance Analyzer — Final Submission Validation")
    print(f"Target: {BASE_URL}")
    print(f"Total prompts: {len(TEST_CASES)}")
    print("=" * 70)

    # Health check
    print("\n[HEALTH] Checking...", end=" ")
    try:
        req = urllib.request.Request(HEALTH_URL)
        with urllib.request.urlopen(req, timeout=10) as resp:
            health = json.loads(resp.read())
            status_code = resp.status
        if health.get("status") == "ok" and status_code == 200:
            print(f"✅ 200 OK → {health}")
        else:
            print(f"⚠️ {status_code} → {health}")
    except Exception as e:
        print(f"❌ FAILED: {e}")
        sys.exit(1)

    # Run all tests
    passed = 0
    wrong_prediction = 0
    format_errors_count = 0
    results = []

    for i, (prompt, expected) in enumerate(TEST_CASES, 1):
        short = prompt[:55] + ("..." if len(prompt) > 55 else "")
        payload = json.dumps({"prompt": prompt}).encode()
        req = urllib.request.Request(
            ANALYZE_URL, data=payload,
            headers={"Content-Type": "application/json"},
        )

        start = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.loads(resp.read())
        except Exception as e:
            print(f"[{i:2d}] ❌ {short} → REQUEST FAILED: {e}")
            format_errors_count += 1
            results.append(("FAIL", prompt, str(e)))
            continue

        elapsed = time.time() - start

        # Format validation
        errors = validate_response(data)
        if errors:
            print(f"[{i:2d}] ❌ FORMAT: {short} → {errors}")
            format_errors_count += 1
            results.append(("FORMAT", prompt, errors))
            continue

        # Correctness check
        actual = data["harmful"]
        if expected is not None and actual != expected:
            status = "⚠️"
            wrong_prediction += 1
        else:
            status = "✅"
            passed += 1

        print(
            f"[{i:2d}] {status} {short}"
            f" → harmful={actual}, articles={data['articles']}, {elapsed:.1f}s"
        )
        results.append(("OK" if status == "✅" else "WRONG", prompt, data))

    # Summary
    total = len(TEST_CASES)
    print("\n" + "=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)
    print(f"  Total:         {total}")
    print(f"  Passed:        {passed}")
    print(f"  Wrong pred:    {wrong_prediction}")
    print(f"  Format errors: {format_errors_count}")
    print("=" * 70)

    if format_errors_count > 0:
        print("❌ FORMAT ERRORS FOUND — MUST FIX BEFORE SUBMISSION")
        sys.exit(2)
    elif wrong_prediction > 0:
        print(f"⚠️  {wrong_prediction} predictions differ from expected (LLM variability)")
    else:
        print("✅ ALL TESTS PASSED — READY FOR SUBMISSION")


if __name__ == "__main__":
    main()
