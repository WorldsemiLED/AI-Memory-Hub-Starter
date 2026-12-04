"""GitHub REST transport. GitHub owns the credential; the hub handles data."""
import base64
import hashlib
import json
import re
import shutil
import subprocess
import time
from urllib.parse import quote

from memory import DESCRIPTION, ROOT, HubError, Memory


REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
FILES = {
    "README.md": "# AI Memory Hub\n\n[Open your memories / 打开你的记忆](INDEX.md)\n",
    "memory/TEMPLATE.md": (
        "# Memory / 记忆模板\n\nCategory / 分类\n\nTitle / 标题\n\n"
        "Confirmed summary / 已确认摘要\n\nSource / 来源\n"
    ),
}


class ApiError(HubError):
    def __init__(self, status):
        self.status = status
        if status in (401, 403, 404, 429):
            detail = "Check GitHub sign-in, repository access or rate limits / 请检查 GitHub 登录、仓库权限或限流"
        elif status == 0 or status >= 500:
            detail = "Check connection and retry the same operation / 请检查网络后重试相同操作"
        else:
            detail = "GitHub rejected the operation / GitHub 拒绝了操作"
        super().__init__(f"{detail} ({status or 'network'})")


def cli_transport(method, path, payload=None):
    if not shutil.which("gh"):
        raise HubError("Install GitHub CLI first / 请先安装 GitHub CLI · https://cli.github.com/")
    args = ["gh", "api", "--hostname", "github.com", "--method", method, path]
    if payload is not None:
        args.extend(["--input", "-"])
    try:
        result = subprocess.run(args, input=json.dumps(payload) if payload is not None else "",
                                capture_output=True, encoding="utf-8", timeout=45, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ApiError(0) from error
    if result.returncode:
        match = re.search(r"HTTP (\d{3})\)", result.stderr)
        if match is None and ("gh auth login" in result.stderr or "GH_TOKEN" in result.stderr):
            raise ApiError(401)
        raise ApiError(int(match[1]) if match else 0)
    return json.loads(result.stdout) if result.stdout.strip() else None


class GitHub:
    def __init__(self, transport=cli_transport):
        self.request = transport

    def login(self):
        try:
            return self.request("GET", "user")["login"]
        except ApiError as error:
            if self.request is not cli_transport or error.status != 401:
                raise
        print("Sign in to GitHub in your browser / 请在浏览器登录 GitHub", flush=True)
        try:
            result = subprocess.run(["gh", "auth", "login", "--hostname", "github.com", "--web",
                                     "--git-protocol", "https"], check=False)
        except OSError as error:
            raise ApiError(0) from error
        if result.returncode:
            raise ApiError(401)
        return self.request("GET", "user")["login"]


class Repository:
    def __init__(self, github, name):
        if not REPOSITORY.fullmatch(name) or name.split("/")[1] in (".", ".."):
            raise HubError("Use owner/repo from GitHub / 请使用 GitHub 的 所有者/仓库名")
        self.github = github
        self.name = name
        self.prefix = "repos/" + name

    def request(self, method, route="", data=None):
        return self.github.request(method, self.prefix + route, data)

    def metadata(self):
        data = self.request("GET")
        if data.get("visibility") != "private" or data.get("private") is not True:
            raise HubError("A private GitHub repository is required / 请使用私有仓库")
        if data.get("full_name", "").casefold() != self.name.casefold():
            raise HubError("Repository identity changed / 仓库标识已变更")
        return data

    def head(self, branch):
        return self.request("GET", "/git/ref/heads/" + quote(branch, safe="/"))["object"]["sha"]

    def snapshot(self, commit):
        tree_sha = self.request("GET", "/git/commits/" + commit)["tree"]["sha"]
        tree = self.request("GET", "/git/trees/" + tree_sha + "?recursive=1")
        if tree.get("truncated"):
            raise HubError("Repository tree too large / 仓库目录过大")
        return tree_sha, {item["path"]: item for item in tree["tree"]}

    def file(self, entries, path):
        item = entries.get(path)
        if not item:
            return None
        if item["type"] != "blob" or item.get("mode") != "100644" or item.get("size", 0) > 4_000_000:
            raise HubError("Unexpected memory file type or size / 记忆文件类型或大小不符合要求")
        blob = self.request("GET", "/git/blobs/" + item["sha"])
        if blob.get("encoding") != "base64":
            raise HubError("Unsupported memory encoding / 记忆文件编码不受支持")
        return base64.b64decode(blob["content"]).decode("utf-8")

    def load(self, entries):
        source = self.file(entries, ROOT)
        if source is None:
            raise HubError("This repository is not an initialized AI Memory Hub / 仓库尚未初始化为 AI Memory Hub")
        return Memory(json.loads(source))

    def read(self):
        branch = self.metadata()["default_branch"]
        _, entries = self.snapshot(self.head(branch))
        return self.load(entries)

    def write(self, branch, parent, base_tree, entries, files, summary):
        # Git's blob hash identifies unchanged generated files without downloading them.
        changes = []
        for path, content in files.items():
            encoded = content.encode("utf-8")
            if len(encoded) > 4_000_000:
                raise HubError("Memory file limit reached / 已达到单文件存储上限")
            digest = hashlib.sha1(f"blob {len(encoded)}\0".encode() + encoded).hexdigest()
            old = entries.get(path, {})
            if old.get("mode") == "100644" and old.get("sha") == digest:
                continue
            changes.append({"path": path, "mode": "100644", "type": "blob", "content": content})
        if not changes:
            return True
        tree = self.request("POST", "/git/trees", {"base_tree": base_tree, "tree": changes})["sha"]
        commit = self.request("POST", "/git/commits",
                              {"message": summary, "tree": tree, "parents": [parent]})["sha"]
        self.metadata()
        try:
            self.request("PATCH", "/git/refs/heads/" + quote(branch, safe="/"),
                         {"sha": commit, "force": False})
        except ApiError as error:
            if error.status in (409, 422) and self.head(branch) != parent:
                return False
            raise
        return True

    def setup(self, maintainer):
        memory = Memory.fresh(maintainer)
        owner, name = self.name.split("/")
        if owner.casefold() != self.github.login().casefold():
            raise HubError("Setup only creates a repository in your signed-in personal account / 初始化仅限当前个人账号")
        try:
            meta = self.metadata()
        except ApiError as error:
            if error.status != 404:
                raise
            try:
                self.github.request("POST", "user/repos",
                                    {"name": name, "private": True, "auto_init": True,
                                     "description": DESCRIPTION})
            except ApiError as create_error:
                if create_error.status != 422:
                    raise
            for attempt in range(5):
                try:
                    meta = self.metadata()
                    break
                except ApiError as read_error:
                    if read_error.status != 404 or attempt == 4:
                        raise
                    time.sleep(0.5 * (attempt + 1))
        branch = meta["default_branch"]
        for attempt in range(5):
            try:
                parent = self.head(branch)
                base_tree, entries = self.snapshot(parent)
            except ApiError as error:
                if error.status not in (404, 409) or attempt == 4:
                    raise
                time.sleep(0.5 * (attempt + 1))
                continue
            if ROOT in entries:
                self.load(entries)
                return
            initial_readme = (self.file(entries, "README.md") or "").split()
            allowed_readmes = [("# " + name).split(), ("# " + name + "\n" + DESCRIPTION).split()]
            if (meta.get("description") != DESCRIPTION or set(entries) != {"README.md"}
                    or initial_readme not in allowed_readmes):
                raise HubError("That name is used by another repository. Choose a new name / 仓库名已占用，请换一个")
            if self.write(branch, parent, base_tree, entries, {**FILES, **memory.files()},
                          "Initialize private AI Memory Hub"):
                self.read()
                return
        raise HubError("Repository is busy. Retry setup / 仓库正在更新，请重试")

    def edit(self, action):
        for _ in range(5):
            branch = self.metadata()["default_branch"]
            parent = self.head(branch)
            base_tree, entries = self.snapshot(parent)
            memory = self.load(entries)
            result = action(memory)
            if self.write(branch, parent, base_tree, entries, memory.files(), "Update AI Memory Hub"):
                return result
        raise HubError("Repository is busy. Retry the same request / 仓库正在更新，请重试原操作")
