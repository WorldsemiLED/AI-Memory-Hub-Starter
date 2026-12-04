"""Isolated GitHub REST contract fixture. Every data object stays in the test process."""
import base64
import hashlib
import json

from github_store import ApiError
from memory import DESCRIPTION


class FakeGitHub:
    def __init__(self):
        self.head = None
        self.private = True
        self.files = {}
        self.description = DESCRIPTION
        self.race = None
        self.failure = None
        self.trees = {}
        self.commits = {}
        self.blobs = {}
        self.counter = 0

    def create(self, name="ai-memory"):
        self.head = "initial"
        self.files = {"README.md": f"# {name}\n"}

    def blob(self, content):
        raw = content.encode()
        sha = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        self.blobs[sha] = raw
        return sha

    def tree(self, files):
        sha = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        self.trees[sha] = dict(files)
        return sha

    def __call__(self, method, endpoint, payload=None):
        if self.failure is not None:
            status = self.failure
            self.failure = None
            raise ApiError(status)
        if endpoint == "user":
            return {"login": "paper-otter"}
        if endpoint == "user/repos":
            assert method == "POST" and payload["private"] and payload["auto_init"]
            if self.head:
                raise ApiError(422)
            self.create(payload["name"])
            return {}
        prefix = "repos/paper-otter/ai-memory"
        assert endpoint.startswith(prefix), endpoint
        if not self.head:
            raise ApiError(404)
        route = endpoint[len(prefix):]
        if not route:
            return {"visibility": "private" if self.private else "public", "private": self.private,
                    "default_branch": "main", "description": self.description,
                    "full_name": "paper-otter/ai-memory"}
        if route == "/git/ref/heads/main":
            return {"object": {"sha": self.head}}
        if route.startswith("/git/commits/"):
            sha = route.rsplit("/", 1)[1]
            if sha == self.head:
                return {"tree": {"sha": self.tree(self.files)}}
            return {"tree": {"sha": self.commits[sha]["tree"]}}
        if route.startswith("/git/trees/"):
            assert route.endswith("?recursive=1")
            sha = route.rsplit("/", 1)[1].split("?")[0]
            return {"tree": [{"type": "blob", "mode": "100644", "path": path,
                              "sha": self.blob(content)}
                             for path, content in self.trees[sha].items()]}
        if route.startswith("/git/blobs/"):
            raw = self.blobs[route.rsplit("/", 1)[1]]
            return {"encoding": "base64", "content": base64.b64encode(raw).decode()}
        if (method, route) == ("POST", "/git/trees"):
            files = dict(self.trees[payload["base_tree"]])
            for change in payload["tree"]:
                files[change["path"]] = change["content"]
            return {"sha": self.tree(files)}
        if (method, route) == ("POST", "/git/commits"):
            self.counter += 1
            sha = str(self.counter)
            self.commits[sha] = payload
            return {"sha": sha}
        if (method, route) == ("PATCH", "/git/refs/heads/main"):
            if self.race:
                operation, self.race = self.race, None
                operation()
            commit = self.commits[payload["sha"]]
            assert payload["force"] is False
            if commit["parents"] != [self.head]:
                raise ApiError(422)
            self.head = payload["sha"]
            self.files = dict(self.trees[commit["tree"]])
            return {}
        raise AssertionError((method, route))
