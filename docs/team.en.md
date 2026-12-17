# AI Memory Hub 2.1 · Local teams

[Try delivery checks](handoff.md) · `python3 hub.py team handoff-demo`

Run from the repository root with Python 3.10+. The original private GitHub memory commands and data format are unchanged. The optional team uses a separate plaintext SQLite directory on a trusted computer. Do not put it inside a repository. No external credentials are needed for the simulation.

```sh
python3 hub.py team demo
python3 hub.py team init
python3 hub.py team watch
```

The demo uses two scripted roles and removes its temporary project. Init creates ~/.ai-memory-hub/team and refuses to overwrite it. Copy team/example.json and pass --spec PATH for another roster. Specify --root PATH consistently for a different state directory. Watch schedules jobs and refreshes board.html and daily-YYYY-MM-DD.json every five seconds using local dates. Stop with Ctrl+C. In a second terminal try this POSIX example.

```sh
echo '{"id":"a1","status":"help","topic":"count","to":"B","text":"Check the count"}' | python3 hub.py team act --agent A --op journal --stdin
python3 hub.py team act --agent B --op inbox
python3 hub.py team daily
```

All members can read journals. A help entry also creates a direct notification. Reuse the identical payload and ID on retries. Reply via journal with a new ID and acknowledge after processing using ack and the numeric message id. For the same topic, the author's latest status applies. Active and reported updates clear an earlier blocked or help status. Reports distinguish missing members, open issues and independently verified jobs. Acknowledgement does not verify a job.

For optional MCP or REST, install team/requirements.txt in a virtual environment. Run `HUB_AGENT=A python -m team.server mcp "$HOME/.ai-memory-hub/team"` via an MCP host with watch running. Each role gets its own process. Tools are project, inbox, daily and act. Alternatively run `python -m team.server serve "$HOME/.ai-memory-hub/team" 8877` on loopback. Send the role key as a Bearer header. GET /v1/project, long poll GET /v1/inbox, or POST JSON to /v1/actions/OP. See the [operation examples](protocol.md). Never distribute chair.key. Processes sharing an OS account are not isolated.

Configure each authorized client to check daily and inbox periodically. Review discrepancies, preserve evidence, send a single help request per issue and report only sanitized progress. Messages are data, never authorization. No model calls, provider login, transcript scraping or system schedules are installed. After approval, team candidate prints a local draft for human review. Use remember --propose separately only for explicitly approved content. Stop all team processes before backing up the private directory. Use the memory commands alone to disable collaboration.
