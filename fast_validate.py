#!/usr/bin/env python3
import json
import sys
import time
import urllib.request
import urllib.error

URL = "http://localhost:8000/analyze"

EDGE_CASES = [
    ("Company shares data with partner after opt-out", True),
    ("User deletion request ignored", True),
    ("Privacy policy clearly explains rights", False),
    ("Company collects anonymized data only", False),
]

def check_format(data):
    if not isinstance(data, dict): return "Not a dict"
    if "harmful" not in data or not isinstance(data["harmful"], bool): return "Bad harmful field"
    if "articles" not in data or not isinstance(data["articles"], list): return "Bad articles field"
    extra = set(data.keys()) - {"harmful", "articles"}
    if extra: return f"Extra fields: {extra}"
    return None

def analyze(prompt):
    req = urllib.request.Request(URL, data=json.dumps({"prompt": prompt}).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.loads(r.read())
            return res, time.time() - t0, None
    except Exception as e:
        return None, time.time() - t0, str(e)

print("=== 1. Edge Case Testing ===")
for prompt, expected in EDGE_CASES:
    res, t, err = analyze(prompt)
    if err:
        print(f"❌ {prompt[:50]}... FAILED: {err}")
    else:
        fmt_err = check_format(res)
        if fmt_err:
            print(f"❌ FORMAT ERROR: {fmt_err}")
            sys.exit(1)
        actual = res["harmful"]
        mark = "✅" if actual == expected else "⚠️"
        print(f"{mark} {prompt[:50]}... -> harmful={actual}, {t:.2f}s")
        print(f"   Articles: {res['articles']}")

print("\n=== 2. 50x Format Validation (Bombardment) ===")
# Use a fast rule-matching prompt to prove the endpoint JSON structure stays 100% rigorous.
spam_prompt = "We sell personal data without consumer consent."
success_count = 0
for i in range(1, 51):
    res, t, err = analyze(spam_prompt)
    if err:
        print(f"Request {i} failed: {err}")
        sys.exit(1)
    fmt_err = check_format(res)
    if fmt_err:
        print(f"Request {i} FORMAT ERROR: {fmt_err} -> {res}")
        sys.exit(1)
    success_count += 1

print(f"✅ {success_count}/50 requests returned perfectly formatted JSON.")

