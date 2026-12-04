# 常见问题 · FAQ

**我只用聊天版 AI，可以吗？ / Is a chat-only AI enough?**

有私有 GitHub 读取权限就可读记忆。第一次建库、保存或解决冲突，交给能运行工具且有写权限的 AI。

A chat assistant with authorized private GitHub access can read. Use a tool-capable writer for creation, saving and conflict review.

**AI 找不到仓库怎么办？ / The AI cannot find the hub.**

核对登录账号、私有仓库授权和默认分支。让 AI 打开主页链接指向的文件，并复述一条虚构测试记忆。

Check the account, access and default branch. Ask it to open the exact index file and read back a fictional test entry.

**能自动收集所有聊天吗？ / Does it collect all conversations?**

请在有权查看原聊天的地方主动提炼，再选择要保存的内容。定期维护可以检查共享仓库，跨聊天访问由各平台决定。

Ask the AI that can see the conversation to draft a summary, then choose what to save. Scheduled maintenance checks the shared repository. Conversation access depends on the platform.

**写了两版会怎样？ / What if two versions disagree?**

已有记忆保持有效。AI 可以展示候选，你决定接受或拒绝。相同内容重复写入会跳过。

The current entry stays active. The AI can show the proposal and you decide whether to accept it. Identical text is skipped.

**哪里保存？ / Where is it stored?**

记忆、索引和历史在你的 GitHub 私有仓库。本地配置保存仓库标识。给某个 AI 访问权后，它可以按自身政策处理读到的数据。私有仓库仍不适合放凭证或无权共享的资料。

Memories, index and history live in your private GitHub repository. The local config stores only its identifier. Authorized AI providers may process what they read under their own policies. Keep credentials and restricted data out of the hub.

**如何停用？ / How do I stop using it?**

停止定期任务，在 GitHub 撤销相关应用授权。移除本机 Skill 或启动器不会删除仓库。删除单条记忆文件也不会自动清除历史。

Stop recurring jobs and revoke the relevant GitHub access. Removing the launcher or skill leaves the GitHub repository in place. Removing an entry does not erase Git history.
