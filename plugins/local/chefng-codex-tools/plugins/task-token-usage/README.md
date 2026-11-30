# 任务 Token 用量

这是一个本地、只读的 Codex 插件，用来查看每个任务累计消耗的 token。

仓库与完整安装说明：<https://github.com/CheFng/codex-task-token-usage>

插件提供三个 MCP 工具：

- `list_task_token_usage`：列出任务及累计 token，支持筛选、排序和是否包含归档任务。
- `get_task_token_usage`：查看单个任务，并从任务记录中读取输入、缓存输入、输出、推理输出拆分。
- `summarize_task_token_usage`：统计总量、平均值、中位数和消耗最高的任务。

## 数据与隐私

- 只读访问本机 `CODEX_HOME`（默认是 `~/.codex`）中的最新 `state_*.sqlite`。
- 单任务明细只解析对应 rollout 文件里的 `token_count` 事件，不读取或返回对话正文。
- 不连接网络，不修改 Codex 数据库。
- 这些数字是 Codex 本地任务累计统计，不等同于 API 账单金额。
- 正在运行的任务会持续更新统计；需要最终数值时，请在任务结束后重新查询一次。

## 使用

安装并启用插件后，请新建一个 Codex 任务，然后可以直接说：

- “查看最近每个任务的 token 消耗。”
- “按 token 从高到低列出前 20 个任务，包括已归档任务。”
- “查看任务 `<任务 ID>` 的 token 明细。”
- “汇总 D:\\Projects 下所有任务的 token。”
