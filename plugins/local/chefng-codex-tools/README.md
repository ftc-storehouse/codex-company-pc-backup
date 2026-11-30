# Codex Task Token Usage

一个本地、只读的 Codex 插件，用来查看每个任务累计消耗的 token，并提供单任务明细和总体排行。

## 功能

- 列出 Codex 任务及累计 token，支持标题、任务 ID、工作目录筛选。
- 按 token、创建时间、更新时间或标题排序。
- 查看单个任务的输入、缓存输入、输出、推理输出和总量。
- 汇总任务总量、平均值、中位数及高消耗任务排行。
- 支持包含或排除已归档任务。
- 全程只读，不联网，不修改 Codex 数据库。

## 安装要求

- Codex 桌面端或支持插件的 Codex CLI。
- Python 3.10 或更高版本，并且可以通过 `python` 命令启动。

## 安装

添加 GitHub marketplace：

```text
codex plugin marketplace add CheFng/codex-task-token-usage
```

安装插件：

```text
codex plugin add task-token-usage@chefng-codex-tools
```

安装后重启 Codex 或新建任务，让 Codex 加载新的 MCP 工具。

### 从本地源码安装

```text
git clone https://github.com/CheFng/codex-task-token-usage.git
codex plugin marketplace add ./codex-task-token-usage
codex plugin add task-token-usage@chefng-codex-tools
```

## 使用示例

安装后可以直接对 Codex 说：

- “查看最近每个任务消耗的 token。”
- “按 token 从高到低列出前 20 个任务，包括已归档任务。”
- “查看任务 `<任务 ID>` 的 token 明细。”
- “汇总 `D:\\Projects` 下所有任务的 token。”

## MCP 工具

| 工具 | 说明 |
|---|---|
| `list_task_token_usage` | 列出任务和累计 token，支持筛选、排序与分页数量限制。 |
| `get_task_token_usage` | 查看指定任务的累计 token 及输入、缓存、输出、推理拆分。 |
| `summarize_task_token_usage` | 汇总总量、平均值、中位数和消耗最高的任务。 |

## 数据来源与隐私

插件只读取当前用户的 `CODEX_HOME`，默认位置为 `~/.codex`：

- 从最新的 `state_*.sqlite` 读取任务 ID、标题、更新时间和 `tokens_used`。
- 单任务明细只解析对应 rollout 文件中的 `token_count` 事件。
- 不读取或返回聊天正文。
- 不上传任务数据，不连接任何外部服务。
- 不修改 Codex 数据库或任务文件。


## 注意事项

- 显示的是 Codex 本地累计统计，不等同于 API 账单金额。
- 正在运行的任务会持续更新；需要最终值时请在任务结束后重新查询。
- Codex 的本地数据库结构属于产品内部实现。插件会自动寻找最新的 `state_*.sqlite`，但未来版本若调整字段，可能需要同步更新。

## 项目结构

```text
.
├── .agents/plugins/marketplace.json
├── plugins/task-token-usage/
│   ├── .codex-plugin/plugin.json
│   ├── .mcp.json
│   ├── README.md
│   └── scripts/server.py
├── LICENSE
└── README.md
```

## 开发与验证

检查 Python 语法：

```text
python -m py_compile plugins/task-token-usage/scripts/server.py
```

插件的 MCP 服务仅使用 Python 标准库，不需要安装额外依赖。

## License

[MIT](LICENSE)
