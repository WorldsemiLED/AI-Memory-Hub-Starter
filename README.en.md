# AI Memory Hub · V3.0

**One brief from you. A team of AI agents to see it through.**

### Sound familiar?

**Just got an AI assistant working the way you like, and now you have to teach another one?**

Your assistant finally knows how you like reports written and which details matter. Switch tools and you find yourself explaining your preferences and project history all over again.

**Lost access to your AI halfway through a project?**

An account gets suspended or a service shuts down. What did you decide last time? Why did you change it? What's left to do? If the answers live only in that chat, the next assistant has to piece the project back together.

**Ever had an AI confidently misunderstand you?**

You ask for a change to the closing shot. It recuts the entire video. Now you have to check the whole thing again.

We ran into these problems too. That's why we built **AI Memory Hub** and made it open source.

## What can AI Memory Hub do for you?

- **Bring a new assistant up to speed.** Save the preferences, experience and working methods you choose in your own private repository. Give a new assistant access so it can start with that context.
- **Pick up where another agent left off.** Record completed work, the reasons behind decisions and the next step in a handover pack. For tasks that are safe to repeat, name a backup. After a timeout, it reads the pack, restates the progress and continues from the last checkpoint.
- **Give your work a second pair of eyes.** Agents propose ideas independently and challenge each other's assumptions. For a video edit, one changes the closing shot. Another checks the rest against the original and verifies that captions match the audio. The reviewer can send it back for a fix and check again.

**The experience you build up should go with you when you switch AI tools.**

## Try a handover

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

## Why would an LED company build an AI tool?

I'm Yin Hua Ping, founder of WorldSemi (华彩威). We make LED driver chips and individually addressable color LEDs. If you've ever built a project with LED strips, you might recognize the WS2812B, WS2813 or WS2815.

A circuit diagram tells the next engineer how the parts connect. It rarely tells them why we changed the previous design or what we've already tried. When I handed a project to a new AI assistant, I found myself answering those same questions.

I wanted to keep that knowledge and share what we learned along the way. Use the tool, adapt it to your own work, and tell us where it falls short or what works better for you.

**We built LEDs you can control individually to light up together. Now we're helping AI agents think independently and work together.**

Yin Hua Ping (老尹AI) · [MIT license](LICENSE)
