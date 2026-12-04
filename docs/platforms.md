# 平台接入 · Platform access

先用 [部署指令](prompts.md)。有本机命令权限的版本可运行 Starter。只有 GitHub 读取权限的版本可打开私有仓库索引，首次部署或写入交给本机 AI。下面的支持情况来自平台文档，当前候选版未完成各真实客户端端到端验收。

| 平台 / Platform | 如何接入 / How to connect | 能力边界 / Limits |
|---|---|---|
| ChatGPT | Settings → Apps → GitHub，按权限界面选择自己的记忆仓库。打开默认分支的 `INDEX.md`。 / Connect GitHub in Apps settings and open the index on the default branch. | 官方 GitHub app 用于读取，建库或写入请用 Codex 或其他本地执行器。团队账号若有 Skills，可由管理员按平台规则安装。支持的定时任务可先试读；等待实际结果。 / GitHub app read path. Use a local runner for writes. Skill and scheduled task availability depends on plan and configuration. |
| Codex | 把 `skills/ai-memory-hub/` 整个复制到工作区 `.agents/skills/` 下，由 Codex 打开可信安装包并运行。 / Place the skill folder under the workspace's `.agents/skills/` and have Codex run the package. | 运行本机工具、网络和 GitHub 权限取决于环境。云端沙箱不等同于本机登录。 / Local execution, network and credentials are environment-dependent. |
| Cursor | 在项目的 `.cursor/skills/` 下放 Skill 文件夹，通过 Agent 运行安装包。 / Place the folder under project `.cursor/skills/` and run the package with Agent. | 验证终端权限和该电脑的 GitHub 登录。 / Verify terminal access and GitHub login in that environment. |
| Muse / Muse Code | 聊天版先试读授权仓库，失败就用本机工具。Muse Code 用其 Skills 功能和终端运行安装包。 / In chat, test an authorized read. In Muse Code, use its skill support and terminal to run the package. | 聊天版的私有 GitHub、写入和后台权限因版本而异。Muse Code 的调度成功以执行回执为准。 / Chat access and scheduled execution need a real capability check. |
| Grok / Grok Build | 聊天版先验证授权仓库的读取工具。Grok Build 按其 Skill 文档安装，使用能运行脚本的环境。 / Test the chat connector if available. In Grok Build, install using its skill guide and run the package in a tool-enabled environment. | 聊天版、Grok Bot 与 Grok Build 的权限按产品分别验证。 / Verify each product's permissions separately. |

即使平台能定时运行，任务也只使用已授权的资料。请在原对话中主动请求提炼，或把你确认的摘要交给有写权限的 AI。 / A scheduler can only use sources it can access. Ask for distillation in the original chat or hand an approved summary to a writer.

Sources / 官方资料

- [ChatGPT GitHub app](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt) · [ChatGPT scheduled tasks](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt) · [Build skills](https://learn.chatgpt.com/docs/build-skills)
- [Codex Skills](https://developers.openai.com/codex/skills) · [Cursor Skills](https://cursor.com/changelog/2-4)
- [Muse Code](https://dev.meta.ai/docs/muse-code) · [Grok Build Skills](https://docs.grok.com/build/agents-window/skills)
