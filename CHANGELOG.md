# AI Memory Hub 2.0.0 · 2026-12-17

[中文指南](docs/team.md) · [English guide](docs/team.en.md)

保留原有私有 GitHub 记忆库和命令。新增可选的本地团队模式，支持定向求助、去重回执、工作日志、跨日跟进、每日汇总、离线看板、提案互评、超时接管、异议处理和成果复核。运行 `python3 hub.py team demo` 离线试用。

本版不收集其他平台聊天。定时检查、主动分析和模型唤醒由用户授权的客户端执行。团队日志与密钥只在本地保存，不自动同步到 GitHub。现有用户可直接换用本版，无需迁移记忆。停用团队进程即可继续单独使用原有记忆功能。

Optional local collaboration alongside the existing private GitHub memory store. Try the offline demo, then connect trusted clients via CLI, REST or MCP. The team module does not start external models or upload journals. Keep the state directory private and separate from source control.

## Validation

macOS, Python 3.14.7. Run `python3 -m unittest discover` from the repository root. With team/requirements.txt installed, 29 tests cover the original memory and installer fixtures, independent CLI processes, a running scheduler, MCP stdio, REST restart, deduplication, access checks, handover and review. Two transport tests skip without the optional dependencies. Memory tests simulate GitHub. Windows, Linux, long-running autonomous operation and provider-specific model integrations have not been certified.
