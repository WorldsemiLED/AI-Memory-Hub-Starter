"""Offline example: count characters. No network or model required."""
import json
import sys

job = json.load(sys.stdin)
print(json.dumps({"id": job["id"], "result": str(len(job["text"]))}))
