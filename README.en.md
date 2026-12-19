# AI Memory Hub · V3.0

### One brief from you. A team of AI agents to see it through.

[简体中文](README.md) · [Try the demo](#try-a-handover) · [About WorldSemi](#worldsemi) · [Setup](#start-in-three-steps)

## Sound familiar?

You spend months getting an AI assistant to understand your habits, how you think, and the business you run. Then you find another AI that suits you better. Do you really have to start all over again?

What happens if your account gets suspended, a platform shuts down, or a model becomes unavailable? What happens to the experience you've built up, the projects you're working on, and the tasks still on your list?

Have you ever had an AI confidently give you the wrong answer because it misunderstood what you wanted? You correct it again and again, only to find it making new mistakes.

**I've been there too. That's why I built AI Memory Hub and made it open source.**

## Three problems we want to help you solve

### 🧠 Teach one assistant and bring others up to speed

Choose which memories, knowledge, work habits, and lessons to share with agents across different platforms and models.

When you try a new assistant, it can get to know you and how you work much faster. You spend less time explaining things all over again.

### 🔄 Switch AI assistants and keep your work moving

When someone leaves a company, a good handover helps the next person pick up where they left off.

If an agent suddenly becomes unavailable, another authorized agent can use shared memories, work logs, task progress, and past decisions to continue from the latest saved checkpoint.

**The knowledge you've built up should belong to you.**

### 🤝 One AI can make mistakes. Give it teammates who can catch them.

Why leave an important task entirely to one AI?

With a team of agents, you can ask them to:

- Think independently and propose different approaches.
- Challenge each other's assumptions, look for gaps, and make the case against a proposal.
- Discuss the trade-offs and agree on a better plan.
- Divide the work according to their strengths.
- Check each other's work, verify results, and correct mistakes.

Our goal is to help AI assistants such as ChatGPT, Claude, Gemini, Grok, and Muse work together like a real team.

**You set the goal. The AI team works together to deliver it.**

## Try a handover

Run `python3 hub.py team takeover-demo` from the source directory with Python 3.10+ for a local simulation. Expect a checkpoint of 3, a result of 5 and an accepted review. [Guide](docs/continuity.md) · [Task cards](docs/cards.md) · [中文](README.md)

External agents need authorized clients and running workers. Only recorded context transfers. Model weights, account permissions and proprietary assets stay with their providers. Reconcile uncertain external outcomes before retrying.

[简体中文](README.md) · [Quick start](docs/quickstart.md#english) · [Platform guide](docs/platforms.md) · [FAQ](docs/faq.md)

<a id="worldsemi"></a>

## Why would a company that makes chips and LEDs build an AI tool?

I'm Yin Hua Ping, also known as Lao Yin, founder of WorldSemi (华彩威).

Our team develops LED driver chips, intelligent lighting controls, and color LEDs. If you're an electronics engineer, a maker, or a smart lighting enthusiast, you may have used our WS2812B, WS2813, or WS2815 products.

Running a business, exploring emerging technologies, and investing have all led me to the same question. How can AI help us think, make decisions, and get things done?

Once, I asked two AI assistants to help me make a short video. One told me it had sent the video for review. The other said it had never arrived.

I'd brought in two assistants and somehow ended up being the messenger.

That experience is one of the reasons we built AI Memory Hub.

**We believe good technology should benefit more people.**

That's why we're sharing what we've learned and making our tools open source. We'll keep exploring how AI can help people in manufacturing and share the ideas that prove useful along the way. We'd love for you to join us and see what else we can do together.

We gave you control over each individual LED so you could let your imagination run free and bring your ideas to life in light and color.

Today, we hope this little tool will help different AI assistants work together, bring out the best in each one, and give you even more room to create.

**Good lighting is a pleasure to look at.**<br>
**Good tools are a pleasure to use.**

To us, the greatest value of innovation is helping more people turn their ideas into reality.

— Lao Yin, founder of WorldSemi (华彩威)

---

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

Yin Hua Ping (老尹AI) · [MIT license](LICENSE)
