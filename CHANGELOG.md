# AI Memory Hub 3.0.0

[分工和接替](docs/continuity.md) · 批量分工、任务交接包、主动交班、授权替补、签收记录与按版本整理的看板。日报分开统计卡片与旧任务。升级前停用旧客户端并备份团队目录。

Role-specific assignments, explicit checkpoints, portable handover notes, authorized failover, receipt tracking and current-version dashboards. Existing cards do not opt into replay. Back up team data first.

# AI Memory Hub 2.3.0

[双向任务卡](docs/cards.md) · 定向执行与独立审核，按连续回执更新进度，掉线后核对产物，按版本保留共享状态。旧团队升级前请停服务并备份。

Pair-scoped cards, opt-in review workers, durable receipts, revision history and board status. Local protocol only. Platform scheduling and remote writes depend on separate authorization.

# AI Memory Hub 2.2.0

本地按需唤醒、定向交付通知、续租、失败核对和交付约束。[试用和升级说明](docs/wake.md)

Opt-in workers, bounded replies, guarded retries and required delivery manifests. Back up team state before upgrading. External clients and scheduling remain separate.

# AI Memory Hub 2.1.0 · 2026-12-18

[交付与验收 · Delivery guide](docs/handoff.md)

新增可选的本地交付清单、分版本签收与验收、冲突识别、缺件看板、文件摘要和等待收件命令。现有私有记忆库无需迁移。停止旧进程并备份团队目录后整体更新，避免混跑。回退时使用原版本和对应备份。

Optional local handoff batches, separate receipt and acceptance, conflict detection, pending owners, digest and wait commands. No memory migration. Stop old clients, back up the team directory and update clients together. Restore the matching backup when rolling back. External agents still require adapters.

# AI Memory Hub 2.0.0 · 2026-12-17

[中文指南](docs/team.md) · [English guide](docs/team.en.md)

保留原有私有 GitHub 记忆库和命令。新增可选的本地团队模式，支持定向求助、去重回执、工作日志、跨日跟进、每日汇总、离线看板、提案互评、超时接管、异议处理和成果复核。运行 `python3 hub.py team demo` 离线试用。

本版不收集其他平台聊天。定时检查、主动分析和模型唤醒由用户授权的客户端执行。团队日志与密钥只在本地保存，不自动同步到 GitHub。现有用户可直接换用本版，无需迁移记忆。停用团队进程即可继续单独使用原有记忆功能。

Optional local collaboration alongside the existing private GitHub memory store. Try the offline demo, then connect trusted clients via CLI, REST or MCP. The team module does not start external models or upload journals. Keep the state directory private and separate from source control.

## Validation

macOS, Python 3.14.7. Run `python3 -m unittest discover` from the repository root. With team/requirements.txt installed, 29 tests cover the original memory and installer fixtures, independent CLI processes, a running scheduler, MCP stdio, REST restart, deduplication, access checks, handover and review. Two transport tests skip without the optional dependencies. Memory tests simulate GitHub. Windows, Linux, long-running autonomous operation and provider-specific model integrations have not been certified.
