# 全虚构演示 · The Paper Kite Club

人物、俱乐部和习惯均为虚构。使用空的独立测试库。 / All people, club details and preferences are fictional. Use an empty test hub.

1. 给写入 AI“彗星”发部署指令。查看空白主页及 Private 标记。 / Ask writer AI “Comet” to deploy and open the empty private index.
2. 对彗星说「请记住：纸鸢俱乐部的练习风筝用绿色飘带。」使用 `projects/practice-kite` 记忆键。 / Save “The Paper Kite Club uses a green ribbon on its practice kite” under `projects/practice-kite`.
3. 授权第二位 AI“月兔”读取主页，问它飘带是什么颜色。预期绿色。让它提交相同内容时应跳过重复。 / Give reader AI “Moon Rabbit” access and ask for the ribbon color. Expected: green. If it also has write access, an identical submission should be skipped.
4. 给有写权限的 AI 说「有人提议换成蓝色」。它保留原有绿色，显示蓝色待确认。 / Ask a writer to propose blue. Green remains active while blue awaits review.
5. 明确确认使用蓝色。由有写权限的 AI 接受候选。另一位 AI 刷新后应答蓝色，版本应为 v2。 / Approve blue. An authorized writer accepts it. A fresh read should show blue and revision v2.

此文是复现脚本，真实 AI 验收时记录实际账号、时间和成败，不在公开记录中放授权信息。 / This is a runbook. Keep account and permission evidence in the private test record.
