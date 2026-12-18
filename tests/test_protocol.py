import unittest, tempfile, sys, asyncio
from unittest.mock import patch
from team.hub import *
from team.manage import candidate
import importlib.util


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "p"
        self.keys = init(self.root, **json.loads(Path("team/example.json").read_text(encoding="utf-8")))

    def c(self, a, op="view", **kw):
        return call(self.root, self.keys[a], op, kw)

    def start(self):
        for a in "ABC":
            self.c(a, "heartbeat")
            self.c(a, "propose", text=a)
        for a in "ABC":
            self.c(
                a,
                "review",
                comments={b: "风险" for b in "ABC" if b != a},
                vote="A" if a != "A" else "B",
            )
        self.c("chair", "tick")

    def test_blind(self):
        self.c("A", "propose", text="private")
        self.assertNotIn("private", dump(self.c("B")))
        with self.assertRaises(ValueError):
            self.c("A", "send", to="*", text="leak")
        with self.assertRaises(ValueError):
            self.c("B", "audit")

    def test_auth(self):
        with self.assertRaises(ValueError):
            call(self.root, "wrong", "view")
        for action in ("pay", "publish", "email", "tick"):
            with self.assertRaises(ValueError):
                self.c("A", action)
        self.assertEqual(len(self.c("chair", "audit")), 6)

    def test_recovery(self):
        self.start()
        self.c("A", "save", job="成本", epoch=1, text="one", percent=30)
        with patch("team.hub.time.time", return_value=time.time() + 65):
            self.c("B", "heartbeat")
            self.c("chair", "tick")
            j = self.c("B")["jobs"]["成本"]
            self.assertEqual((j["owner"], j["checkpoint"]["text"]), ("B", "one"))
            for a, e in [("A", 1), ("A", 2), ("B", 1)]:
                with self.assertRaises(ValueError):
                    self.c(a, "submit", job="成本", epoch=e, text="overwrite")
            self.c("B", "submit", job="成本", epoch=2, text="two")

    def test_rework(self):
        self.start()
        self.assertIsNone(self.c("A")["jobs"]["风险"]["owner"])
        for e in [1, 2]:
            self.c("A", "submit", job="成本", epoch=e, text=str(e))
            with self.assertRaises(ValueError):
                self.c("A", "verify", job="成本", epoch=e, text="self", accept=True)
            self.c("B", "verify", job="成本", epoch=e, text="peer", accept=e == 2)
            self.c("chair", "tick")
        j = self.c("C")["jobs"]
        self.assertEqual(len(j["成本"]["versions"]), 2)
        self.assertEqual(j["风险"]["owner"], "C")
        with self.assertRaises(ValueError):
            candidate(self.root)

    def test_mail(self):
        self.start()
        self.c("A", "send", to="B", text="direct")
        self.assertNotIn("direct", dump(self.c("C")))
        i = self.c("B")["messages"][-1]["id"]
        self.c("B", "ack", id=i)
        self.assertEqual(self.c("A")["messages"][-1]["ack"], ["B"])

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "optional mcp")
    def test_mcp(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def check():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "team.server", "mcp", str(self.root)],
                env={"HUB_AGENT": "A"},
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as c:
                await c.initialize()
                self.assertEqual(
                    {x.name for x in (await c.list_tools()).tools},
                    {"project", "act", "daily", "inbox", "wake", "card"},
                )
                self.assertIn(
                    "包装", (await c.call_tool("project", {})).content[0].text
                )
                response = await c.call_tool("act", {
                    "operation": "handoff",
                    "data": {"action": "plan", "batch": "mcp", "sender": "B", "items": ["x"]},
                })
                self.assertFalse(response.isError)
                self.assertEqual(self.c("B", "inbox")[0]["body"]["batch"], "mcp")
                card = await c.call_tool("card", {"data": {
                    "action":"send","name":"sample","to":"B","text":"hello","seq":1,"version":1
                }})
                self.assertFalse(card.isError)
                self.assertEqual(self.c("B","card",action="list")[0]["text"],"hello")
                wake = await c.call_tool("wake", {"data": {
                    "action":"send","name":"mcp1","to":"B","text":"hello"
                }})
                self.assertFalse(wake.isError)
                self.assertEqual(self.c("B","wake",action="claim")["text"], "hello")
                for tool in ("daily", "inbox"):
                    self.assertFalse((await c.call_tool(tool, {})).isError)
                self.assertFalse(
                    (
                        await c.call_tool(
                            "act", {"operation": "propose", "data": {"text": "MCP方案"}}
                        )
                    ).isError
                )

        asyncio.run(check())
        self.assertEqual(self.c("A")["plans"]["A"], "MCP方案")

    @unittest.skipUnless(
        importlib.util.find_spec("mcp"), "optional server dependencies"
    )
    def test_rest_restart(self):
        import subprocess, socket, httpx

        with socket.socket() as sk:
            sk.bind(("127.0.0.1", 0))
            port = str(sk.getsockname()[1])
        with httpx.Client(
            base_url="http://127.0.0.1:" + port + "/v1/",
            trust_env=False,
            headers={"Authorization": "Bearer " + self.keys["A"]},
        ) as c:
            for turn in range(2):
                p = subprocess.Popen(
                    [sys.executable, "-m", "team.server", "serve", self.root, port]
                )
                try:
                    for _ in range(100):
                        try:
                            r = c.get("project")
                            break
                        except httpx.ConnectError:
                            time.sleep(0.05)
                    else:
                        self.fail("startup")
                    self.assertIsNone(p.poll())
                    self.assertEqual(
                        c.get(
                            "project", headers={"Authorization": "Bearer invalid"}
                        ).status_code,
                        403,
                    )
                    if turn == 0:
                        self.assertEqual(c.post("actions/card",json={
                            "action":"send","name":"restart","to":"B","text":"safe","seq":1,"version":1
                        }).status_code,200)
                        self.assertEqual(c.post("actions/wake",json={
                            "action":"send","name":"restart","to":"B","text":"offline"
                        }).status_code,200)
                        self.assertEqual(c.post("actions/handoff", json={
                            "batch": "rest", "action": "plan", "sender": "B", "items": ["x"]
                        }).status_code, 200)
                        self.assertEqual(
                            c.post(
                                "actions/propose", json={"text": "persist"}
                            ).status_code,
                            200,
                        )
                    else:
                        self.assertEqual(c.post("actions/card",json={"action":"list"}).json()[0]["text"],"safe")
                        self.assertEqual(c.post("actions/card",json={"action":"recover"}).status_code,403)
                        messages = c.get("inbox", headers={
                            "Authorization": "Bearer " + self.keys["B"]
                        }).json()
                        self.assertEqual(messages[-1]["body"]["batch"], "rest")
                        self.assertEqual(r.json()["plans"], {"A": "persist"})
                        claim=c.post("actions/wake",headers={"Authorization":"Bearer "+self.keys["B"]},json={"action":"claim"}).json()
                        self.assertEqual(claim["text"], "offline")
                        self.assertEqual(c.post("actions/wake",json={"action":"finish","id":claim["id"],"token":claim["token"]}).status_code,403)
                finally:
                    p.terminate()
                    p.wait(5)
