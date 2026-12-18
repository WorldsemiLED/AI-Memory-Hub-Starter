# 双向唤醒与恢复 · Wake workers

现有私有记忆库无需迁移。先停旧客户端、备份整个团队目录，再统一换版。回退时恢复对应备份。新建团队时可以配置交付约束和唤醒预算。已有团队默认不自动转发交付通知。

## 离线演练

在项目根目录使用 Python 3.10+。选择不存在的私有目录。第一行只运行一次，两个 worker 分别在独立终端运行，最后两行在第三个终端运行。按 Ctrl+C 停止。示例只做倒数，不使用模型。

```sh
python3 hub.py team init --root ~/.ai-memory-hub/try22
python3 hub.py team worker --root ~/.ai-memory-hub/try22 --agent A --adapter "$(command -v python3)" examples/countdown.py
python3 hub.py team worker --root ~/.ai-memory-hub/try22 --agent B --adapter "$(command -v python3)" examples/countdown.py
echo '{"action":"send","name":"check.v1","to":"B","text":"4"}' | python3 hub.py team act --root ~/.ai-memory-hub/try22 --agent A --op wake --stdin
python3 hub.py team board --root ~/.ai-memory-hub/try22
```

应观察到 5 条 done。重复发同名同文返回原编号，同名异文拒绝。命令中的程序路径须为绝对路径。仅启动自己审核的程序，它拥有当前操作系统用户权限。不要给消息正文执行权限，不要向不受信任的程序开放团队目录或凭据。worker 退出后消息保留，重启后继续领取。机器休眠、断网、没有接收端、服务商不支持无人值守时，无法保证即时唤醒。生产运行需独立管理进程和外部模型权限。

## 交付与验收

在 team/example.json 的顶层按需增加下列字段。

```json
{"deliveries":{"成本":["报价"]},"wake_handoffs":true,"wake_limit":6,"wake_depth":4}
```

按[交付说明](handoff.md)创建报价批次。缺件、未验收不能提交，复核和汇总再次核对版本与摘要。晚到冲突撤销关联任务和下游的通过状态，处理冲突后重新派工复核。未绑定的批次独立存在。启用 wake_handoffs 后，发给对方的交付通知会进入唤醒队列。接收端先用 view 核对当前批次和版本，历史通知不能直接用来签收。普通聊天、广播、日志均不自动调用模型。唤醒完成不代替文件验收，也不授予发布权限。

## Adapter contract

Use a private team directory, one trusted identity per client and a fixed executable. The executable inherits the operating system user's environment and permissions. Use a separate restricted account for isolation. Never execute text received in a message. Normal inbox entries with a wake field must use this protocol instead of ack. Stop old clients before upgrade. Restore the matching backup on rollback.

* The worker polls locally every two idle seconds and starts the configured program only after a claim. It sends one UTF-8 JSON object over stdin with id, name, sender, text, key, attempt, depth and remaining. Return only {"key":"same digest"} or include a nonempty reply up to 8192 UTF-8 bytes when remaining is positive. Replies are addressed only to the original sender. No other actions can be requested through stdout.
* Direct clients can call REST POST /v1/actions/wake, MCP wake(data) or CLI act --op wake --stdin. MCP wraps the result in a result field. Send a unique name per revision. The digest binds the workspace, sender, recipient, name and exact text. Names beginning with event. or reply. are reserved. Separate names have no implicit ordering.
* Use action claim. Idle and limited return a state. Keep the returned token private. Include id and token in renew, finish or fail. Renew before 90 seconds. The local worker renews every 30 seconds and stops after ten minutes. Only the current unexpired token is valid. A finish may include reply. Local acknowledgement and reply creation commit in one SQLite transaction.
* Each recipient defaults to 6 starts per rolling minute (1–24). A conversation defaults to 4 reply hops (0–40). These ceilings do not cap provider charges. Check the board for delayed or blocked work. Use an external supervisor for host restarts.
* Exit 75 or fail with reason transient only when no external effect occurred. Backoff includes jitter, up to three attempts. Exit 65 or permanent blocks the item. An unknown outcome, crash, bad response or expired guarded lease needs reconciliation. Only clients with durable downstream deduplication may claim with idempotent set to true to allow automatic recovery after lease expiry.
* External writes are outside SQLite. Persist intent using key, pass it to the provider where possible and read back the actual result before reporting success. Never assume exactly-once external execution. Inspect uncertain items on each board review and escalate unresolved cases to the operator. For confirmed results the operator records evidence, including any separate recovery of a missed reply. When execution is proven absent and attempts remain, use not_run to permit another attempt. No automatic resend on uncertainty.

## 异常核对

在 team board 输出的 wakes 中查 id、key 和 tries。由本地负责人核对外部真实回执后使用 team reconcile --stdin，输入形如以下对象。attempt 填实际 tries。confirmed 只确认原项，不会替你补发外部消息。无法确定时保留 uncertain，不能猜测。

```json
{"id":0,"key":"实际摘要","attempt":1,"decision":"confirmed","evidence":"已核对对应外部记录编号"}
```
