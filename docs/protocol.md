# 本地任务协议 · AI Memory Hub 2.0

各成员先 heartbeat，再 propose，所有人提交后再 review。不能投自己，同票按角色名排序。两人时必然同票，建议需要表决时用三人。watch 或 REST 按技能、在线状态、依赖和租期调度。

|操作|示例数据与条件|
|---|---|
|heartbeat|{}，间隔建议租期的三分之一，只更新在线状态|
|propose|{"text":"核算全成本"}，每人一次，集齐公开|
|review|{"comments":{"B":"缺运费","C":"需验证损耗"},"vote":"B"}，覆盖所有其他人，不投自己|
|send|{"to":"B","text":"请复核"}，星号广播，全员默认订阅，提案期禁发|
|ack|{"id":0}，读取 messages 后按编号确认|
|save|{"job":"成本","epoch":1,"percent":30,"text":"材料已核"}，使用最新分配轮次，递增进度续租|
|submit|{"job":"成本","epoch":1,"text":"模拟成果"}，转待审|
|verify|{"job":"成本","epoch":1,"accept":true,"text":"已核算"}，非作者审批，拒绝则重新分配|

轮询 project 获取 phase、jobs、messages。接管从 checkpoint 恢复，不能沿用旧 epoch。按版本读取 versions 和 sha256。网络响应丢失先重读，消息发送未实现幂等。管理端 audit 限 chair。禁止开放公网。无法调度时检查在线人数、技能、权限、上游审批和租期。备份运行数据前停止服务与 MCP，完整加密保存项目目录，代码备份不含运行数据。

项目配置可指定 lead。工作阶段用 Bearer 身份 GET /v1/inbox 等待定向消息，最长约 10 秒，空数组后重连。处理成功后 POST /v1/actions/ack 提交 {"id":消息编号}。invite 传 to、text、request_id，同一发送者重试须保持内容一致。客户端须常驻或按计划启动，消息不执行命令，不会启动外部模型。
负责人用 delegate 传 revision、job、epoch、to、text。管理员在本地执行
`echo '{"revision":0,"to":"C","jobs":{"one":1},"text":"接续"}' | python3 hub.py team transfer --root 项目目录 --stdin`，先用 act --agent A --op view 核对版本。jobs 为空只换负责人，一次最多转一个执行中的任务，接手者须在线且可用。原执行者失去该任务写权，已有复核权保留。
flag、respond、resolve 均传 job、epoch、text，后两者附从零开始的 issue 编号。异议未解决禁止提交和通过。必要时管理员可用 `python3 hub.py team resolve --stdin` 从标准输入接收相同参数。全部通过后用 `python3 hub.py team merge --root 项目目录` 输出经摘要验证的 Markdown，不自动合并代码或发布。
