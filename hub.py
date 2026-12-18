#!/usr/bin/env python3
"""AI Memory Hub command line for agents and desktop launchers."""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from github_store import GitHub, Repository
from memory import CATEGORIES, HubError, Memory


def config_path():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AI Memory Hub" / "config.json"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ai-memory-hub" / "config.json"


def save_config(path, repository):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with handle:
            json.dump({"repo": repository}, handle)
        os.replace(handle.name, path)
    finally:
        Path(handle.name).unlink(missing_ok=True)


def parser():
    cli = argparse.ArgumentParser(description=__doc__, epilog="Optional local collaboration: python hub.py team --help")
    cli.add_argument("--version", action="version", version="AI Memory Hub 3.0.0")
    cli.add_argument("--repo", help="GitHub owner/repository")
    cli.add_argument("--config", type=Path, default=config_path(), help=argparse.SUPPRESS)
    commands = cli.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("setup", help="Create or reopen your private memory hub")
    setup.add_argument("--name", help="Create under an explicit repository name")
    setup.add_argument("--maintainer", default="ChatGPT")
    commands.add_parser("connect", help="Connect an existing private hub")
    read = commands.add_parser("read", help="Read approved memories")
    read.add_argument("query", nargs="?")
    add = commands.add_parser("remember", help="Record a user-approved memory")
    add.add_argument("category", choices=CATEGORIES)
    add.add_argument("key")
    add.add_argument("--title", required=True)
    bodies = add.add_mutually_exclusive_group(required=True)
    bodies.add_argument("--body")
    bodies.add_argument("--stdin", action="store_true")
    add.add_argument("--source", required=True)
    add.add_argument("--propose", action="store_true")
    maintain = commands.add_parser("maintain", help="Validate records and refresh the index")
    maintain.add_argument("--maintainer", help="Set your preferred maintenance AI")
    watch = commands.add_parser("watch", help="Refresh regularly while this process is running")
    watch.add_argument("--minutes", type=int, default=1440)
    commands.add_parser("pending", help="Read the review queue")
    review = commands.add_parser("review", help="Accept or reject one reviewed proposal")
    review.add_argument("id")
    review.add_argument("decision", choices=["accept", "reject"])
    return cli


def run_cli(argv=None, transport=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "team":
        from team.cli import run
        return run(argv[1:])
    args = parser().parse_args(argv)
    github = GitHub(transport) if transport else GitHub()
    try:
        if args.command == "setup":
            if args.repo:
                raise HubError("Use setup --name NAME, or --repo OWNER/NAME connect / 请使用对应初始化或连接入口")
            if args.name is None and args.config.is_file():
                name = json.loads(args.config.read_text(encoding="utf-8"))["repo"]
                repository = Repository(github, name)
                repository.read()
            else:
                name = f"{github.login()}/{args.name or 'ai-memory'}"
                repository = Repository(github, name)
                repository.setup(args.maintainer)
                save_config(args.config, name)
            branch = repository.metadata()["default_branch"]
            print(f"Ready / 已就绪 · https://github.com/{name}/blob/{branch}/INDEX.md")
            return 0
        if args.command == "connect":
            if not args.repo:
                raise HubError("Specify --repo OWNER/NAME / 请指定仓库")
            Repository(github, args.repo).read()
            save_config(args.config, args.repo)
            print("Connected / 已连接")
            return 0
        if not args.repo and not args.config.is_file():
            raise HubError("Run setup or connect first / 请先初始化或连接")
        name = args.repo or json.loads(args.config.read_text(encoding="utf-8"))["repo"]
        repository = Repository(github, name)
        if args.command == "read":
            result = repository.read().search(args.query)
        elif args.command == "pending":
            result = repository.read().data["pending"]
        elif args.command == "remember":
            body = sys.stdin.read(4001) if args.stdin else args.body
            result = repository.edit(lambda m: m.remember(
                args.category, args.key, args.title, body, args.source, args.propose))
        elif args.command == "review":
            result = repository.edit(lambda m: m.review(args.id, args.decision == "accept"))
        elif args.command == "maintain":
            def maintain(memory):
                if args.maintainer is not None:
                    memory.data["maintainer"] = args.maintainer
                return {"maintainer": memory.data["maintainer"],
                        "confirmed_count": len(memory.data["entries"]),
                        "pending_count": len(memory.data["pending"])}
            result = repository.edit(maintain)
        elif args.command == "watch":
            if args.minutes < 1:
                raise HubError("Choose at least one minute / 间隔至少一分钟")
            try:
                while True:
                    try:
                        count = repository.edit(lambda memory: len(memory.data["pending"]))
                        print(f"Checked / 已检查 · {count} pending / 待确认", flush=True)
                    except HubError as error:
                        print(str(error), file=sys.stderr, flush=True)
                    time.sleep(args.minutes * 60)
            except KeyboardInterrupt:
                return 0
        print(json.dumps(result, ensure_ascii=False) if not isinstance(result, str) else result)
        return 0
    except HubError as error:
        print(str(error), file=sys.stderr)
    except (ValueError, KeyError, OSError, TypeError):
        print("Invalid or inaccessible hub data / 记忆数据无效或无法访问", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(run_cli())
