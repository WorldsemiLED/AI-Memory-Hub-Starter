"""Local operator commands. No network writes."""

from .hub import call, dump, require
import hashlib


def candidate(root):
    return checked(call(root, (root / "chair.key").read_text(), "view"))


def checked(s):
    from .handoff import manifests

    require(s["phase"] == "done")
    require(bool(s["jobs"]))
    for job in s["jobs"].values():
        latest = job["versions"][-1]
        require(
            manifests(s, job) == latest.get("deliveries", {})
            and job["approved"]
            and latest["accepted"] is True
            and latest["reviewer"] == job["approved"]
            and all("resolution" in i for i in job.get("issues", []))
            and latest["author"] != latest["reviewer"]
            and latest["author"] == job["owner"]
            and latest["epoch"] == job["epoch"]
            and hashlib.sha256(latest["text"].encode()).hexdigest() == latest["sha256"]
        )
    return dict(
        title="协作经验待审",
        source="local collaboration",
        body=s["goal"]
        + "\n"
        + s["decision"]["plan"]
        + "\n"
        + dump({n: j["versions"][-1]["text"] for n, j in s["jobs"].items()}),
        status="local_pending",
    )


def assemble(root):
    state = call(root, (root / "chair.key").read_text(), "view")
    checked(state)
    lines = ["# " + state["goal"], "会议决议：" + state["decision"]["plan"]]
    for name, j in state["jobs"].items():
        v = j["versions"][-1]
        lines.extend(
            [
                "## " + name,
                v["text"],
                "提交 "
                + v["author"]
                + " · 复核 "
                + v["reviewer"]
                + " · SHA256 "
                + v["sha256"],
                v["comment"],
            ]
        )
        if v.get("deliveries"):
            lines.append(dump(v["deliveries"]))
        for issue in j.get("issues", []):
            lines.extend([issue["text"], issue["response"], issue["resolution"]])
    return "\n\n".join(lines)
