# 公司电脑 · AI 工具备份

备份日期为 2026-11-30（北京时间）。覆盖 Codex、Claude Code、Antigravity 和当前 SIM-RIG 工作区中检测到的项目级技能与 MCP。

| 内容 | 位置 |
| --- | --- |
| 技能文件与资源（238 份 SKILL.md，含不同客户端的副本） | [skills](skills/) |
| 7 项 Codex MCP 的配置或应用管理记录、Antigravity 和工作区 MCP 样例 | [mcp](mcp/) |
| 14 项在 Codex 配置中启用的插件、其他缓存与 Antigravity 插件记录 | [插件清单](plugins/inventory.json) |
| 两个本地 Codex 插件市场的源码与清单 | [plugins/local](plugins/local/) |
| Codex 配置模板和技能启用状态 | [config](config/) |
| 各客户端的 Orca hooks | [hooks](hooks/) |

## 恢复

1. 按需把 skills/shared-agents、skills/codex、skills/claude 和 skills/antigravity 合并到目标机对应的用户技能目录。Codex 的 .system 由应用管理。恢复项目级技能时，分别放入项目的 .claude/skills 和 .cursor/skills。
2. 从 mcp/codex-home 复制两个 npm 项目到目标 CODEX_HOME 对应目录，再在各自目录运行 `npm ci`。确认 `node` 和 `uvx` 可从 PATH 找到。
3. 替换 [Codex 配置模板](config/codex.config.example.toml) 中的绝对路径占位符，然后把相应段合并到现有配置。Codex Desktop 自行配置 node_repl。旧版飞书 MCP 原处于禁用状态，启用前需在本地补建飞书配置文件。
4. 按插件清单在对应应用里安装应用管理的插件，按需重新连接账号。本地 Codex 插件可从 plugins/local 下的两个市场恢复。插件技能副本用于查阅，安装插件后可由应用加载相应版本。Antigravity 与项目级 MCP 的配置样例在 mcp 对应目录。
5. Orca hooks 依赖目标机上的 Orca。先检查目标机器的 Orca 路径，再合并所需 hooks。

OAuth 授权和登录凭据需要在目标机器重新配置。此快照收录技能、插件源码或安装信息，以及所需的配置模板。
