"""Versioned memory records and deterministic projections."""
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone


class HubError(Exception):
    """An actionable error safe to display."""


CATEGORIES = ("preferences", "projects", "decisions", "knowledge", "lessons")
KEY = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SECRET = re.compile(
    r"(?i)(?:gh[pousr]_[\w]{20,}|github_pat_[\w]{20,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"(?:password|api[_ -]?key|secret|token|密码|密钥)\s*[=:：]\s*\S{6,}|"
    r"(?:sk-(?:proj-)?)[\w-]{20,}|(?:AKIA|ASIA)[A-Z0-9]{16})"
)
ROOT = "memory/store.json"
DESCRIPTION = "Personal private memory created by AI Memory Hub Starter (format 1)"


def canonical(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def checked(text, limit):
    if not isinstance(text, str) or not text.strip() or len(text) > limit:
        raise HubError("Text is empty or too long / 文本为空或超长")
    if any(unicodedata.category(char) == "Cc" and char not in "\n\t" for char in text):
        raise HubError("Invalid control character / 文本含非法控制字符")
    if SECRET.search(unicodedata.normalize("NFKC", text)):
        raise HubError("Possible credential detected / 检测到疑似凭证")
    return text.strip()


def timestamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_id(category, key):
    if category not in CATEGORIES or not isinstance(key, str) or len(key) > 64 or not KEY.fullmatch(key):
        raise HubError("Use a known category and a short lowercase key / 请选择分类并使用短英文标识")
    return f"{category}/{key}"


def check_record(record, fields):
    if not isinstance(record, dict) or set(record) != fields:
        raise HubError("Invalid memory record / 记忆字段无效")
    for key, limit in (("title", 120), ("body", 4000), ("source", 120), ("updated_at", 32)):
        checked(record[key], limit)
    try:
        datetime.strptime(record["updated_at"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise HubError("Invalid timestamp / 时间格式无效") from error


ENTRY = {"title", "body", "source", "updated_at", "revision"}
PENDING = {"title", "body", "source", "updated_at", "target", "base_revision"}


def validate(data):
    if not isinstance(data, dict) or set(data) != {"schema", "maintainer", "entries", "pending"}:
        raise HubError("Unknown memory format / 记忆格式未知")
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise HubError("Unsupported memory format version / 不支持的记忆格式版本")
    checked(data["maintainer"], 120)
    if not isinstance(data["entries"], dict) or not isinstance(data["pending"], dict):
        raise HubError("Invalid memory collections / 记忆集合无效")
    for identity, record in data["entries"].items():
        category, _, key = identity.partition("/")
        record_id(category, key)
        check_record(record, ENTRY)
        if type(record["revision"]) is not int or record["revision"] < 1:
            raise HubError("Invalid revision / 修订号无效")
    for proposal, record in data["pending"].items():
        check_record(record, PENDING)
        target = record["target"]
        if not isinstance(target, str):
            raise HubError("Invalid proposal target / 候选目标无效")
        category, _, key = target.partition("/")
        record_id(category, key)
        revision = record["base_revision"]
        current = data["entries"].get(target, {}).get("revision", 0)
        if (type(revision) is not int or not 0 <= revision <= current
                or proposal != proposal_id(target, revision, record["body"])):
            raise HubError("Invalid proposal revision or ID / 候选修订号或标识无效")


def proposal_id(identity, revision, body):
    material = json.dumps([identity, revision, canonical(body)], ensure_ascii=False)
    return hashlib.sha256(material.encode()).hexdigest()[:24]


def same_category_duplicate(entries, identity, body):
    prefix = identity.split("/")[0] + "/"
    return any(key != identity and key.startswith(prefix) and canonical(value["body"]) == canonical(body)
               for key, value in entries.items())


def literal(text):
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~&:@])", r"\\\1", " ".join(text.split()))


class Memory:
    def __init__(self, data):
        validate(data)
        self.data = data

    @classmethod
    def fresh(cls, maintainer):
        return cls({"schema": 1, "maintainer": maintainer, "entries": {}, "pending": {}})

    def remember(self, category, key, title, body, source, propose=False):
        identity = record_id(category, key)
        record = {"title": checked(title, 120), "body": checked(body, 4000),
                  "source": checked(source, 120), "updated_at": timestamp()}
        old = self.data["entries"].get(identity)
        if old and canonical(old["body"]) == canonical(record["body"]):
            return "duplicate"
        if same_category_duplicate(self.data["entries"], identity, record["body"]):
            return "duplicate"
        base_revision = old["revision"] if old else 0
        proposal = proposal_id(identity, base_revision, record["body"])
        if proposal in self.data["pending"]:
            return f"pending {proposal}"
        if propose or old:
            self.data["pending"][proposal] = dict(record, target=identity, base_revision=base_revision)
            return f"pending {proposal}"
        self.data["entries"][identity] = dict(record, revision=1)
        return "saved"

    def review(self, proposal, accept):
        record = self.data["pending"].get(proposal)
        if record is None:
            raise HubError("Proposal is absent. Refresh the hub / 找不到候选，请重新读取")
        identity = record["target"]
        old = self.data["entries"].get(identity)
        if accept:
            current = old["revision"] if old else 0
            if current != record["base_revision"]:
                raise HubError("This memory changed. Review the latest version first / 记忆已更新，请重新对照")
            if same_category_duplicate(self.data["entries"], identity, record["body"]):
                raise HubError("The same content is already recorded / 已有相同内容")
            self.data["entries"][identity] = {
                **{key: record[key] for key in ("title", "body", "source")},
                "updated_at": timestamp(), "revision": current + 1,
            }
        del self.data["pending"][proposal]
        return "accepted" if accept else "rejected"

    def files(self):
        validate(self.data)
        lines = ["# AI Memory Hub · 共享记忆", "",
                 f"Maintainer / 主维护 AI · {literal(self.data['maintainer'])}", "",
                 "## Confirmed / 已确认", ""]
        for identity, record in sorted(self.data["entries"].items()):
            lines.extend([f"### {literal(record['title'])}", "",
                          f"{identity} · v{record['revision']} · {literal(record['source'])}", "",
                          literal(record["body"]), ""])
        lines.extend(["## Pending review / 待确认", "",
                      f"{len(self.data['pending'])} · [View queue / 查看候选](memory/store.json)", ""])
        return {
            ROOT: json.dumps(self.data, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            "INDEX.md": "\n".join(lines),
        }

    def search(self, query=None):
        return {
            "maintainer": self.data["maintainer"],
            "entries": {key: value for key, value in sorted(self.data["entries"].items())
                        if not query or canonical(query) in canonical(
                            " ".join([key, value["title"], value["body"]]))},
            "pending_count": len(self.data["pending"]),
        }
