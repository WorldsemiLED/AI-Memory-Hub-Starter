import sys, asyncio, os
from contextlib import asynccontextmanager
from pathlib import Path
from .hub import call

root = Path(sys.argv[2])
if sys.argv[1] not in ("mcp", "serve"):
    raise SystemExit("Expected mcp or serve")
if sys.argv[1] == "mcp":
    agent = os.environ["HUB_AGENT"]
    if not agent.isidentifier() or agent.casefold() == "chair":
        raise SystemExit("Invalid agent")


def run(op, data=None):
    return call(root, (root / (os.environ["HUB_AGENT"] + ".key")).read_text(), op, data)


if sys.argv[1] == "mcp":
    from mcp.server.fastmcp import FastMCP

    m = FastMCP("Collaboration")

    @m.tool()
    def project() -> dict:
        """Read project, decisions, visible proposals, inbox and checkpoints."""
        return run("view")

    @m.tool()
    def daily(day: str = "") -> dict:
        """Team activity by local date YYYY-MM-DD, default today."""
        return run("daily", {"day": day})

    @m.tool()
    def inbox() -> list:
        """Pending direct messages. Acknowledge only after processing."""
        return run("inbox")

    @m.tool()
    def card(data: dict) -> dict:
        """Pair-scoped cards and facts. See docs/cards.md."""
        if data.get("action") == "recover":
            raise ValueError("local only")
        return {"result": run("card", data)}

    @m.tool()
    def wake(data: dict) -> dict:
        """Direct request, claim, finish or fail. Keep claim tokens private."""
        return {"result": run("wake", data)}

    @m.tool()
    def act(operation: str, data: dict) -> bool:
        """handoff, journal, heartbeat, propose, review, send, invite, delegate, flag, respond, resolve, ack, save, submit or verify. See README for payloads."""
        if (
            operation
            not in "handoff journal heartbeat propose review send invite delegate flag respond resolve ack save submit verify".split()
        ):
            raise ValueError()
        return run(operation, data)

    m.run()
else:
    import uvicorn
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def route(req):
        try:
            auth = req.headers.get("authorization", "")
            if not auth.startswith("Bearer ") or req.headers.get("origin"):
                return JSONResponse({}, 403)
            if auth[7:] == (root / "chair.key").read_text():
                return JSONResponse({}, 403)
            data = b""
            async for part in req.stream():
                data += part
                if len(data) > 65536:
                    return JSONResponse({}, 413)
            import json

            op = req.path_params.get("op", "view")
            if req.url.path == "/v1/inbox":
                for _ in range(50):
                    messages = await asyncio.to_thread(call, root, auth[7:], "inbox")
                    if messages or await req.is_disconnected():
                        break
                    await asyncio.sleep(0.2)
                return JSONResponse(messages, headers={"Cache-Control": "no-store"})
            if op in ("tick", "transfer", "audit", "wake_status") or (
                op in ("card", "wake")
                and json.loads(data or b"{}").get("action") in ("recover", "reconcile")
            ):
                return JSONResponse({}, 403)
            return JSONResponse(
                await asyncio.to_thread(
                    call, root, auth[7:], op, json.loads(data or b"{}")
                ),
                headers={"Cache-Control": "no-store"},
            )
        except (ValueError, RecursionError, AttributeError):
            return JSONResponse({"error": "denied"}, 403)

    @asynccontextmanager
    async def lifespan(app):
        key = (root / "chair.key").read_text()

        async def supervise():
            while True:
                await asyncio.to_thread(call, root, key, "tick")
                await asyncio.sleep(0.2)

        task = asyncio.create_task(supervise())
        try:
            yield
        finally:
            task.cancel()

    app = Starlette(
        routes=[
            Route("/v1/project", route),
            Route("/v1/inbox", route),
            Route("/v1/actions/{op}", route, methods=["POST"]),
        ],
        lifespan=lifespan,
    )
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(sys.argv[3]),
        access_log=False,
        log_level="warning",
    )
