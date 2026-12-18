# V3.0 · 一句话分工，换人接着做

**适用范围**　面向能调用 Hub 的客户端。你可以把下面一段话交给有权限的协调者，由它把自然语言转成任务卡。Hub 自身不包含语言模型。平台的授权、模型接入和常驻接收端需要单独准备。

> 启动多智能体协作。请围绕这份短视频脚本，让一位同事独立提出开场，另一位查找观众最可能误解的说法。先分别提交，再交换意见。汇总时写明采用和否决的理由，交由制作人之外的成员复核。保存进度、下一步和验收标准。未确认送达时先核对原件，不要重做。

## 1. 先在本机体验接替

Python 3.10+，进入源码根目录。以下演示在临时目录内模拟时间推进，不接入真实模型。

```sh
python3 hub.py --version
python3 hub.py team takeover-demo
```

预期看到 checkpoint 为 3、result 为 5、executor 为 C、stage 为 accepted。A 复核，B 中断，C 只完成剩余两字符。

## 2. 一次创建多张独立任务卡

在 macOS 或 Linux 用尚不存在的练习目录，init 只运行一次。示例使用默认成员 A、B、C。练习数据不要混入正式团队。

```sh
python3 hub.py team init --root ~/.ai-memory-hub/trial30
echo '{"action":"team","name":"opening","text":"审阅开场句：AI 显示成功，东西呢？","members":{"B":{"role":"给一个更有画面感的开头","seq":1},"C":{"role":"找一个可能误导观众的地方，写出反例","seq":1}}}' | python3 hub.py team act --root ~/.ai-memory-hub/trial30 --agent A --op card --stdin
python3 hub.py team board --root ~/.ai-memory-hub/trial30
```

在 board.html 看两份独立任务。每个方向单独连续编号。一次 team 接受 2 至 8 位不同执行者，任一分配失败整体回滚。成员只看到自己的卡，协调者可以读两份结果。等双方提交之后，再由协调者将允许分享的意见发给对方讨论。汇总、分歧判断和实际验收需要调用方组织。不要把示例的字符计数程序用作实际审稿人。

## 3. 为另一张卡指定替补并保存交接包

以下示例延续上一步，向 B 发第二张卡。仅当任务可安全重做、已授权 C 读取整张卡和后续进度时使用 backup。替补应具备所需技能、资料访问权和客户端。Hub 验证团队成员身份与 work 权限，业务能力由发起人判断。

```sh
echo '{"action":"send","name":"outline","version":1,"seq":2,"to":"B","text":"完成口播提纲","backup":"C","replay_safe":true,"brief":{"memory":"采用第一人称","skills":"用日常语言讲述","materials":"已核实的投递记录摘要","decisions":"不使用未经核实的数字","progress":"已选定开场","next":"补充一个交接建议","criteria":"听完能复述一个动作"}}' | python3 hub.py team act --root ~/.ai-memory-hub/trial30 --agent A --op card --stdin
```

复制返回的 id。下面把 CARD_ID 替换成该编号，note 输出可读交接说明，换成 pack 得到含历史的 JSON。导出前检查文字是否包含敏感内容，保存到私有目录。交接包不自动抓取账号聊天、模型参数、文件、音色或完整 Skill。只写允许共享的材料摘要、版本、位置及必要工作方法，接收方仍须获得实际读取权限。

```sh
echo '{"action":"note","id":"CARD_ID"}' | python3 hub.py team act --root ~/.ai-memory-hub/trial30 --agent A --op card --stdin
```

## 4. 客户端交接规则

沿用 [card 接口](cards.md)。以本人身份调用 REST、MCP 或本机 CLI。不要把密钥交给模型。

1. 执行者 claim 后保存返回的 id 和 token。长任务在 120 秒租约到期前调用 renew，或用 checkpoint 写入 context。三者中 renew、checkpoint 需要 id 和 token。context 与 brief 的七个字段相同，每次提交完整快照，追加历史并续租。只在内存中的进度不能恢复。
2. 主动交班用 handover，传 id、token 和完整 context，立即使旧租约失效。原成员未接单达 120 秒或接单后租约过期，预设替补下一次 claim 时可接手。需要替补端保持轮询。没有替补时不自动重做。替补接手后再次失联且结果不明时交管理员核对。
3. 接替者用 pack 取回完整记录，核对最新进度与产物。用 resume 提交 id、token、checksum 和 summary 复述下一步，才能继续 checkpoint 或 save。在等候接替者复述时，中转客户端可用 renew 续租，从本次领取开始累计最多 600 秒。续租不会授予提前交件权限。校验和用于比对内容，不证明复述正确。命令行 card-worker 将 handover 对象传给替补程序，要求其在 id、result 外返回 checksum 和 summary。一次性适配器需在 90 秒内完成，持续写检查点需自建客户端。
4. save 保留产物，ack 代表工作端回执入账。审核人收到后可用 seen 携带 id、proof、summary 单独签收。review 按同版结果审核，也可直接确认收到和给出结论。delivery 的 local 表示仅保存，pending 表示等待接收方确认，confirmed 表示已有签收或审核。外部渠道仍需真实回读，程序无法替人证明阅读。
5. 每条修订沿用原 sender、to、name，version 加一，使用新 seq。看板仅显示最新版本，list 保留历史。日报 card_counts 按本地审核日期和可见范围分别统计通过与退回次数。旧任务 verified 和手写日志独立保留。

**升级与回退**　先停止所有旧客户端、备份整个团队目录，先在副本上验证，避免不同版本同时写入。旧卡没有替补授权，不会自动开放给其他成员。回退时停止新服务并恢复备份，保留升级后新增数据另行核对。

## English

Run the offline demo above. The team action creates independent assignments in one transaction. A coordinator handles discussion and synthesis. For safe-to-repeat work only, send a brief with an authorized backup and replay_safe set to true. Save explicit checkpoints before the 120-second lease expires. The backup polls, reads the pack and submits a resume summary with its checksum. A note is a portable text summary, not a transfer of credentials or provider assets. Stop all clients and back up the private team directory before upgrading.
