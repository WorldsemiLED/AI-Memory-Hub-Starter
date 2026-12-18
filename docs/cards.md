# V2.3 双向任务卡与状态记忆 / Pair-scoped cards

升级先停服务和旧客户端，备份整个私有团队目录。使用 Python 3.10+，无需改动原个人记忆库。降级前停服务并还原备份，不能让两版交替写。一个团队目录对应一个信任域。个人、公司、项目分别建目录及密钥。管理员和本机目录持有人能读全量数据。只传脱敏文本，不把凭据、业务原件或执行命令写进任务。

## 在本机试跑 / Offline walkthrough

在仓库根目录，用不存在的私有目录初始化一次。以下两个服务分别在不同终端运行，Ctrl+C 退出。仅运行审核过的本机程序，子进程拥有相同系统权限。示例不联网、不调用模型，审核器只适用于字符计数。

```sh
python3 hub.py team init --root ~/.ai-memory-hub/try23
python3 hub.py team card-worker --root ~/.ai-memory-hub/try23 --agent B --adapter "$(command -v python3)" examples/card_demo.py
python3 hub.py team card-reviewer --root ~/.ai-memory-hub/try23 --agent A --adapter "$(command -v python3)" examples/card_review.py
```

第三个终端发卡并查进度。反向测试时对调 A/B 再启动另一组服务，每个方向从 1 编号。

```sh
echo '{"action":"send","name":"sample","to":"B","seq":1,"version":1,"text":"hello"}' | python3 hub.py team act --root ~/.ai-memory-hub/try23 --agent A --op card --stdin
python3 hub.py team board --root ~/.ai-memory-hub/try23
```

查看本机 board.html 的执行人、审核人、状态、阻塞和等待对象。watch 命令可定期刷新文件。ready 待接单，running 执行中，saved 已保存待补回执，review 待审核，accepted 通过，returned 退回，uncertain 须核对。只有任务名和状态等元数据进入卡片看板，不公开正文。卡名也需脱敏。

## 接口 / Protocol

CLI 用 team act --op card --stdin，REST 用 POST /v1/actions/card，MCP 用 card(data)，沿用团队身份认证。下列 action 均在 JSON 对象内。数据库写事务串行，适合小团队。CLI 通过受信操作员读取本地密钥。不要给外部智能体整个目录。

* send 如上。发起人须有 verify 权限，同时负责审核，接收者须有 work 权限。每对有方向的成员按 seq 连续编号。相同 name 和 version 重投必须保持 seq 和 text 不变。异文或复用序号返回 conflict 并记审计。退回后同名版本加一、另用新序号。list 查看本人相关卡片，cursor 加 to 查连续落账位置，缺号时保持在缺口前。落账指已交件，不代表通过审核。
* claim 返回本人待办 id、token 等，空闲时返回 idle，限流时 limited。save 带 id、token 和 result，返回 proof。ack 带 id 和 proof，回执与位置同时提交。保存后掉线，下次 claim 先核验已存结果再补回执并返回 recovered，不重复调用执行器。外部执行必须用 id 另做去重。任务输入与结果各限 4096 UTF-8 字节。
* review 带 id、proof、accept 布尔值和 reason。自动审核先 claim_review 领取，再附 token 提交。只允许无外部副作用的审核程序，超时可再次审核，总计最多三次，耗尽后由原审核人手动 review。执行与审核共享每分钟 wake_limit。两类适配器均从 stdin 读 JSON，90 秒内写 JSON 到 stdout，分别返回 id/result 或 id/proof/accept/reason。详见 examples。自动判定仅适用于已约定范围，不授权外发或业务操作。
* 执行租约 120 秒，未保存就失联时暂停。核对外部产物后，管理员本机 team recover-card --root DIR --stdin 提交 id、attempt、evidence、decision。证实没执行用 not_run，证实已完成用 confirmed 并带 result 与 proof（team.cards.digest 对结果 JSON 字符串的 SHA-256）。证据不足保持暂停。哈希只检验内容一致性。
* publish 带 to、name、revision、source、text。facts 返回有权看到的来源、记录时间、修订历史。读取 history 中 revision 对应的字符串键。高版本为当前，低版本只保留历史，同版异文或来源不一致返回 conflict。不同发送人独立保留，不能代替事实核查。

## 边界 / Limits

Local workers poll the shared Hub every two seconds when idle. Sender reviews, recipient executes. Only use trusted adapters. Saved results survive restarts. Unknown external outcomes require evidence before retry. Separate directories isolate private, company and project state. Back up the whole team directory before upgrading.

工作端需保持运行。外部平台需要独立客户端、定时调度或人工授权的中转。GitHub 私有仓库可承载经筛选的任务摘要，默认不自动上传和写回。平台只读、休眠、断网或需批准时无法保证即时触达。旁聊回传和私有仓库直接回写是不同的通路。没有配置适配器时不会唤醒任何商业 AI。
