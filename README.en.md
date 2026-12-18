# AI Memory Hub · V3.0

**Swap the AI, keep the memory.**

**Replace the agent, never drop the work.**

**One person gives the order. An AI team delivers.**

What happens when the AI handling your project becomes unavailable halfway through? Keep the knowledge and the latest checkpoint in a workspace you control.

- **Shared memory.** Give authorized assistants access to selected memories in your private repository.
- **Teamwork.** Send one brief with distinct roles. Ask one agent to develop a proposal and another to look for counterexamples.
- **Cross-checks.** Separate delivery from review. A different participant checks the result and can return it for revision.
- **Continuity.** Name a backup for work that is safe to repeat. After timeout, the backup reads the handover, restates progress and continues.

Run `python3 hub.py team takeover-demo` from the source directory with Python 3.10+ for a local simulation. Expect a checkpoint of 3, a result of 5 and an accepted review. [Guide](docs/continuity.md) · [Task cards](docs/cards.md) · [中文](README.md)

External agents need authorized clients and running workers. Only recorded context transfers. Model weights, account permissions and proprietary assets stay with their providers. Reconcile uncertain external outcomes before retrying.

[简体中文](README.md) · [Quick start](docs/quickstart.md#english) · [Platform guide](docs/platforms.md) · [FAQ](docs/faq.md)

## Start in three steps

1. Paste the [setup prompt](docs/prompts.md) into a local tool-capable AI, such as Codex or Cursor.
2. Sign in or approve access in your browser when GitHub asks, and create your private memory repository.
3. Open your index link and check that a second authorized AI can read the same repository.

Already have Python and GitHub CLI? Extract the package and open `install.command` on macOS or `install.cmd` on Windows. On Linux, run `./install.sh`. A chat-only AI with authorized GitHub read access can use the index link.

Five minutes and three main steps are design targets. The [acceptance report](docs/acceptance.md) distinguishes simulation from real deployments.

## Your memory stays under your control

Private by default, stored in your GitHub account. Duplicate memories are skipped, proposed changes that disagree with a saved memory await your decision, and revisions live in your repository history. A local worker can pick up tasks automatically. External AI platforms need their own connection and scheduling. Access follows your permissions, including repository collaborators, admins, and whoever holds the local directory. Guard them, and never store secrets in memory.

## Versions and features

**V3.0** · [Handover packs and authorized failover](docs/continuity.md)

**V2.3** · [Pair-scoped task cards, review workers and revision history](docs/cards.md) · Opt-in local adapters. External services need their own clients.

**V2.2** · [Wake workers and recovery](docs/wake.md) · Start an opt-in local adapter to process direct requests. Each external platform needs an authorized client.

[Try delivery checks](docs/handoff.md) · `python3 hub.py team handoff-demo`

**V2.1 · Optional local teamwork.** Run `python3 hub.py team demo` for an offline simulation with two roles. Your existing private memory repository stays unchanged. Real agents require separate clients and scheduling.

[Team guide](docs/team.en.md) · [Release notes](CHANGELOG.md)

Published by **WorldSemi**. Founded by **Yin Hua Ping (尹华平)**. Outreach brand **老尹AI**. [MIT license](LICENSE).
