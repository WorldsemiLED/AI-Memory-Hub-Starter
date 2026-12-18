"""Opt-in local adapter. No message can specify a command or destination."""

import json
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path
from .hub import call, dump, require


def invoke(root, key, command, job, ref):
    # Do not pass a lease or team credentials over stdin. The executable is trusted.
    with tempfile.TemporaryFile() as out, subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=out,
        stderr=subprocess.DEVNULL,
        shell=False,
    ) as child:
        try:
            payload = dump(job).encode()
            for _ in range(20):
                try:
                    child.communicate(payload, timeout=30)
                    break
                except subprocess.TimeoutExpired:
                    payload = None
                    call(root, key, "wake", dict(ref, action="renew"))
            else:
                raise TimeoutError()
        finally:
            if child.poll() is None:
                child.kill()
        if child.returncode:
            return {
                "action": "fail",
                "reason": {75: "transient", 65: "permanent"}.get(
                    child.returncode, "unknown"
                ),
            }
        out.seek(0)
        raw = out.read(16385)
        require(len(raw) <= 16384)
        answer = json.loads(raw)
        require(
            type(answer) is dict
            and set(answer) in ({"key"}, {"key", "reply"})
            and answer["key"] == job["key"]
        )
        result = {"action": "finish"}
        if "reply" in answer:
            reply = answer["reply"]
            require(
                job["remaining"] > 0
                and type(reply) is str
                and reply.strip()
                and len(reply.encode()) <= 8192
            )
            result["reply"] = reply
        return result


def once(root, key, command):
    require(command and Path(command[0]).is_absolute())
    job = call(root, key, "wake", {"action": "claim"})
    if "state" in job:
        return job["state"]
    ref = {"id": job["id"], "token": job.pop("token")}
    try:
        outcome = invoke(root, key, command, job, ref)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        outcome = {"action": "fail", "reason": "unknown"}
    # Retry only the transaction, never the adapter.
    for attempt in range(3):
        try:
            call(root, key, "wake", dict(ref, **outcome))
            return "done" if outcome["action"] == "finish" else "failed"
        except sqlite3.OperationalError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def serve(root, key, command):
    while True:
        try:
            outcome = once(root, key, command)
        except (sqlite3.OperationalError, ValueError):
            outcome = "stale"
        if outcome != "done":
            time.sleep(2)
