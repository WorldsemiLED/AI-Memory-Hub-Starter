"""Offline JSON adapter for loopback checks only. No model or network."""
import json
import sys

job = json.load(sys.stdin)
n = int(job["text"])
if not 0 <= n <= 40:
    raise ValueError()
result = {"key": job["key"]}
if n:
    result["reply"] = str(n - 1)
print(json.dumps(result))
