# 交付与验收 · Delivery and review

Run from the repository root with Python 3.10+. The demo uses a temporary local database and two simulated roles. No account, upload or model needed.

在项目目录运行。临时演示先显示重复、漏交、退回，再显示修正后的结果。无需登录，不连接模型。

```sh
python3 hub.py team handoff-demo
```

## 两个客户端 · Two clients

下面是 POSIX 终端的独立示例。使用本机私有目录，勿放入同步盘或代码库。仅初次创建时运行 init。已有团队可以沿用目录及密钥。演示中的两个身份由可信操作员模拟，实际接入应分开保管各自凭据。

Use a private directory outside the checkout. Skip init for existing teams. The operator simulates both roles here. In production each trusted adapter should use only its own credential.

```sh
root="$HOME/.ai-memory-hub/example-21"
python3 hub.py team init --root "$root"
deliver() {
  printf '%s' "$2" | python3 hub.py team act --root "$root" --agent "$1" --op handoff --stdin
}
deliver B '{"batch":"art","action":"plan","sender":"A","items":["cover","audio"]}'
python3 hub.py team wait --root "$root" --agent A --timeout 5
hash=$(printf red | python3 hub.py team digest)
item="\"batch\":\"art\",\"item\":\"cover\",\"version\":1,\"sha256\":\"$hash\""
deliver A "{$item,\"action\":\"send\"}"
# In this offline example the received bytes are also "red".
test "$(printf red | python3 hub.py team digest)" = "$hash" && deliver B "{$item,\"action\":\"receive\"}"
# Only after checking the content
deliver B "{$item,\"action\":\"accept\"}"
python3 hub.py team board --root "$root"
```

现在 cover 通过，audio 仍缺，打开工作目录中的 board.html 可见 1/2。看板由 board 或 watch 刷新。成员可用 team act --agent B --op view 查看 handoffs。状态按批次独立于提案和任务阶段，任务 done 不代表交付通过，交付通过也不会授权合并或发布。

Expect cover accepted, audio missing (1/2). Use board or watch to refresh board.html. Inspect handoffs in view. Batch approval and project phases are independent. Neither authorizes publication.

## 协议 · Protocol

- plan 由有 verify 权限的接收方按原需求创建，指定另一位有 work 权限的成员。清单 1–128 项，批次与条目名限 1–64 个字母、数字、下划线、点或短横线。修改清单另开批次。
- send 从版本 1 开始。相同版本和 SHA-256 重发只增加重复计数，不再提醒。不同摘要触发 conflict，撤销该项通过状态。查清冲突后发下一版。旧回执、跳号和越权操作会被拒绝。
- receive 由接收方用实际收到的字节计算 SHA-256，例如 python3 hub.py team digest < file.bin。请实际打开文件，不要复制发送方摘要冒充签收。无法读取时可用发送记录发 reject，注明原因。accept 必须在 receive 后，由接收方确认质量。reject 需附 reason（1–256 字符），只重交该项，版本加一。历史记录见 team audit。
- wait 等待本地未读消息，超时返回空数组（默认 30 秒，范围 0–3600）。处理后用原有 ack 确认实际消息 id。重复读取不删除消息。重连先查 view，按当前版本和下一位负责人处理。ack 不等于 receive 或 accept。
- REST 使用 POST /v1/actions/handoff，MCP 使用 act(operation="handoff", data=...)。接入方式见[团队指南](team.md)。不传文件、路径、密钥或私密内容。摘要和退回理由对团队可见。仅使用可信客户端，Hub 无法证明操作者真的试听或阅读。外部文件交换、质量判断和唤醒模型需要独立配置。

The reviewer (verify) freezes the expected IDs before the sender (work) starts. Send one item per operation, starting at version 1. Identical repeats increment a counter without notifying again. Conflicting hashes block approval until a new version. Compute the digest independently on the receiving end. Mark receive only for readable data, then accept after inspection or reject with a short reason. Unreadable sends can be rejected directly. Only rejected or conflicting items can advance one version. Stale approvals fail. See audit for history.

Wait returns unacknowledged inbox messages or [] after the timeout. Recheck current state after reconnecting and ack processed message IDs separately. REST and MCP use the same payloads as the CLI. Files travel separately. Digests and reasons are team-visible. Use trusted clients. The ledger cannot verify subjective quality or start a third-party model.
