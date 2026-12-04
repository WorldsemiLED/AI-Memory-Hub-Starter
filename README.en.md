# AI Memory Hub

**Your AI may change. Your memory stays yours.**

Tired of explaining the same preferences and context every time you switch AI? Keep the memories you choose in your own private GitHub repository, ready for the AIs you authorize.

[简体中文](README.md) · [Quick start](docs/quickstart.md#english) · [Platform guide](docs/platforms.md) · [FAQ](docs/faq.md)

1. Paste the [setup prompt](docs/prompts.md) into a local tool-capable AI, such as Codex or Cursor.
2. Sign in or approve access in your browser when GitHub asks.
3. Open your index link and check that a second authorized AI can read it.

Already have Python and GitHub CLI? Extract the package and open `install.command` on macOS or `install.cmd` on Windows. On Linux, run `./install.sh`. A chat-only AI with authorized GitHub read access can use the index link.

Five minutes and three main steps are design targets. The [acceptance report](docs/acceptance.md) distinguishes simulation from real deployments.

The hub is private by default and stored in your GitHub account. Duplicate memories are skipped, proposed changes that disagree with a saved memory await your decision, and revisions live in your repository history. You may enable periodic maintenance in an authorized runtime.

Published by **WorldSemi**. Founded by **Yin Hua Ping (尹华平)**. Outreach brand **老尹AI**. [MIT license](LICENSE).
