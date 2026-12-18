# AI Memory Hub

**V2.3** · [双向任务卡、断点补回执与状态记忆](docs/cards.md) · 指定执行人和审核人，查看谁在做、卡在哪里。

**V2.2** · [自动唤醒与异常恢复](docs/wake.md) · 启动本地接收端后，指定消息可以自动调用预先配置的程序。真实平台需要各自的客户端和授权。

[试用交付对账、退回重交和离线收件](docs/handoff.md) · `python3 hub.py team handoff-demo`

**V2.1 · 共享记忆，也能协作。** 保留原有私有记忆库，新增可选的本地团队日志、协助请求、每日汇总、交叉审核和看板。

在项目根目录运行 `python3 hub.py team demo`，用两名模拟成员离线走完一轮。无需 GitHub 登录。接入真实智能体需另行配置客户端和调度。

[团队协作指南](docs/team.md) · [更新与验证范围](CHANGELOG.md)

**AI可以更换，记忆不必重来。**

换一个 AI，还要重讲你的偏好、背景和工作方式？把你选中的长期记忆放在自己的 GitHub 私有仓库，让你授权的 AI 接着用。

[English](README.en.md) · [极简教程](docs/quickstart.md) · [平台能力](docs/platforms.md) · [常见问题](docs/faq.md)

## 开始

1. 把[部署指令](docs/prompts.md#第一次部署)复制给能运行本机工具的 AI，例如 Codex、Cursor 或其他已授权的本机智能体。
2. GitHub 提示时，在浏览器登录或授权。
3. 打开 AI 返回的记忆主页。让第二个 AI 读取，同步效果以实际读回为准。

已有 Python 和 GitHub CLI 的电脑，也可解压安装包后运行对应启动器。macOS 选择 `install.command`，Windows 选择 `install.cmd`，Linux 用终端运行 `./install.sh`。会话型 AI 能读但无法部署时，可以只给它主页链接。

**五分钟、三步是设计目标。** [验收记录](docs/acceptance.md)区分模拟测试和真实部署，还未测得普通用户成功率。

## 你的记忆由你控制

默认创建你的私有仓库。工具仅向 GitHub 发送操作必需的数据。重复内容跳过、有分歧的更新等你确认，历史版本留在你的仓库里。定期维护可选，须由有权限的工具执行。

由 **WorldSemi** 发布，项目发起人 **尹华平（Yin Hua Ping）**，传播品牌 **老尹AI**。采用 [MIT 协议](LICENSE)。
