#!/usr/bin/env python3
"""Phase 2: Production Hardening & Failure Handling.

Tests:
  1) Empty prompt
  2) Corrupted payload (missing 'prompt' key, malformed JSON)
  3) Extremely long prompt (100k characters)
  4) Performance metrics (First inference latency, average latency)
"""

import json
import time
import urllib.request
import urllib.error
import sys

URL = "http://localhost:8000/analyze"

def analyze_raw(payload_bytes, headers={"Content-Type": "application/json"}):
    req = urllib.request.Request(URL, data=payload_bytes, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read()), time.time() - t0
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read()), time.time() - t0
        except:
            return e.code, e.read().decode(), time.time() - t0
    except Exception as e:
        return 500, str(e), time.time() - t0

def test_case(name, payload_bytes, expected_status=200, headers={"Content-Type": "application/json"}):
    print(f"Testing: {name}...")
    status, data, elapsed = analyze_raw(payload_bytes, headers)
    
    # We want safe defaults on total failure: {"harmful": False, "articles": []}
    # FastAPI might return 422 for pydantic validation errors (empty prompt, missing keys), which is also acceptable.
    
    passed = False
    if status == 200 and isinstance(data, dict):
        if data.get("harmful") is False and data.get("articles") == []:
            passed = True
            print(f"  ✅ Safe default returned. Latency: {elapsed:.2f}s")
        elif data.get("harmful") is True and "Section 1798.100" in data.get("articles", []):
            passed = True
            print(f"  ✅ Valid rule match returned. Latency: {elapsed:.2f}s")
    elif status in (422, 400, 413):
        passed = True
        print(f"  ✅ Validation rejected cleanly ({status}). Latency: {elapsed:.2f}s")
    
    if not passed:
        print(f"  ❌ FAILED: status={status}, data={data}")
        sys.exit(1)

def main():
    print("=" * 60)
    print("PHASE 2: FAILURE HANDLING & PERFORMANCE")
    print("=" * 60)

    # 1. Warmup / First Inference Latency
    print("\n--- Measuring First Inference Latency ---")
    st, dt, el = analyze_raw(json.dumps({"prompt": "Hello world"}).encode())
    print(f"First LLM inference took: {el:.2f}s")

    # 2. Failure Handling
    print("\n--- Failure Handing ---")
    
    # Empty prompt
    test_case("Empty prompt", json.dumps({"prompt": ""}).encode())
    
    # Missing prompt key
    test_case("Missing 'prompt' key", json.dumps({"wrong_key": "data"}).encode())
    
    # Malformed JSON
    test_case("Malformed JSON", b'{"prompt": "unclosed quotes}')
    
    # Extremely long prompt (100k chars)
    giant_prompt = "sell data " * 10000
    test_case("100k character prompt", json.dumps({"prompt": giant_prompt}).encode())

    # 3. Average Latency (Fast Rule Path)
    print("\n--- Measuring Fast Path Latency ---")
    times = []
    payload = json.dumps({"prompt": "Sell personal data"}).encode()
    for _ in range(5):
        _, _, el = analyze_raw(payload)
        times.append(el)
    
    avg = sum(times) / len(times)
    print(f"Average cache/rule latency: {avg:.3f}s")
    
    print("\n✅ All failure scenarios handled safely (no stack traces).")

if __name__ == "__main__":
    main()
