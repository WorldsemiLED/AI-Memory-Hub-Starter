"""Executable GH test double for running the real desktop launcher end to end."""
import json
import os
import sys
from pathlib import Path

from github_store import ApiError
from tests.fake_github import FakeGitHub

state = Path(os.environ["HUB_FIXTURE_STATE"])
server = FakeGitHub()
if state.exists():
    server.__dict__.update(json.loads(state.read_text()))
    server.blobs = {key: value.encode() for key, value in server.blobs.items()}
method = sys.argv[sys.argv.index("--method") + 1]
route = sys.argv[sys.argv.index("--method") + 2]
payload = json.load(sys.stdin) if "--input" in sys.argv else None
try:
    result = server(method, route, payload)
except ApiError as error:
    print(f"gh: fixture (HTTP {error.status})", file=sys.stderr)
    sys.exit(1)
snapshot = {key: value for key, value in server.__dict__.items() if key != "blobs"}
# Snapshots regenerate blobs on tree lookup. Persist blobs for later API calls.
snapshot["blobs"] = {key: value.decode() for key, value in server.blobs.items()}
state.write_text(json.dumps(snapshot))
print(json.dumps(result))
