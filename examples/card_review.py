"""Read-only reviewer for the offline character-count example only."""

import json
import sys

job = json.load(sys.stdin)
expected = str(sum(1 for _ in job["text"]))
print(
    json.dumps(
        dict(
            id=job["id"],
            proof=job["proof"],
            accept=expected == job["result"],
            reason="expected " + expected,
        )
    )
)
