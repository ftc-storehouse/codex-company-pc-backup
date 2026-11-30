---
name: bb-browser
description: 强大的信息获取与浏览器自动化工具。通过本机受管 Chrome 浏览器 + 用户已登录态，获取公域和私域信息（如抖音、小红书、知乎、微博、B站、Twitter/X、Reddit、GitHub 等）。当用户要求搜索或读取抖音、小红书、知乎、微博、B站等需要登录态的平台内容，或执行网页信息提取与浏览器自动化操作时使用。
---

# bb-browser - 信息获取与浏览器自动化

## 本机已配置环境与快捷命令（优先使用）

- 本机已全局安装 `bb-browser`（v0.14.2，纯 CLI 模式，通过终端命令调用；不支持 `--mcp` 参数）。
- 受管 Chrome 登录态持久化在 `C:\Users\H\.bb-browser\browser\user-data`，已同步 145+ 社区 adapter，并额外配置了本机私有抖音适配器 `C:\Users\H\.bb-browser\sites\douyin\search.js`。

### 抖音 & 小红书高频命令（复用已登录会话）

```powershell
# 抖音搜索（本机私有适配器，支持动态切换关键词与数量）
bb-browser site douyin/search "关键词" --count 15 --json

# 小红书搜索（sort 可选: general / latest / likes / comments / collects）
bb-browser site xiaohongshu/search "关键词" --json
bb-browser site xiaohongshu/search "关键词" --sort likes --json

# 小红书读取笔记正文与评论（传入搜索结果返回的完整 URL，包含 xsec_token）
bb-browser site xiaohongshu/note "<完整笔记URL>" --json
bb-browser site xiaohongshu/comments "<完整笔记URL>" --json

# 检查小红书登录态
bb-browser site xiaohongshu/me --json
```

> **Windows 排查提示**：
> - 如返回未登录或触发滑块/图形验证，请提示用户在弹出的 `bb-browser` Chrome 窗口中手动完成登录或验证，切勿尝试绕过验证。
> - 如遇到 `Daemon did not start in time`，先执行 `bb-browser daemon stop` 再重试，或检查 `127.0.0.1:19824` 端口是否被残留 `node.exe` 占用。
> - 在 PowerShell 中调用 `bb-browser eval` 时，尽量避免在 JS 字符串里嵌套双引号（优先使用单引号），防止 PowerShell 参数转义导致 `SyntaxError`。

---

## 核心价值

通过浏览器 + 用户登录态，可以获取：
- 公域信息：任意公开网页、搜索结果、新闻资讯
- 私域信息：内部系统、企业应用、登录后页面、个人账户数据

还可以代替用户执行浏览器操作：表单填写、按钮点击、数据提取、截图保存、批量操作。运行在用户真实浏览器中，复用已登录账号。

## Site 系统 — 把任何网站变成命令行 API

site 系统是 bb-browser 的核心特性，通过 adapter 将网站功能 CLI 化，覆盖 36+ 平台。

```bash
# 常用命令
bb-browser site list                          # 列出所有 adapter
bb-browser site info <name>                   # 查看 adapter 参数与示例
bb-browser site <name> [args...]              # 运行 adapter
bb-browser site update                        # 更新社区 adapter 库（不会覆盖 ~/.bb-browser/sites/ 私有适配器）

# 更多平台示例
bb-browser site twitter/search "Claude Code"  # 搜索推文
bb-browser site zhihu/hot                     # 知乎热榜
bb-browser site github/repo owner/repo        # 仓库信息
bb-browser site youtube/transcript <video_id> # 获取字幕
bb-browser site reddit/thread <url>           # 帖子详情
bb-browser site eastmoney/stock "茅台"         # 股票查询
bb-browser site weibo/hot                     # 微博热搜
bb-browser site arxiv/search "transformer"    # 论文搜索
```

详细用法与平台列表：参见 [references/site-system.md](references/site-system.md)
创建自定义 adapter：参见 [references/adapter-development.md](references/adapter-development.md)

## 快速开始（通用浏览器操作）

```bash
bb-browser open <url>                # 打开页面（返回 tabId）
bb-browser snap -i --tab <tabId>     # 获取可交互元素快照（v0.14+ 命令为 snap）
bb-browser click @5 --tab <tabId>    # 点击元素
bb-browser fill @3 "text" --tab <id> # 填写输入框
bb-browser close --tab <tabId>       # 完成后关闭 tab
```

## Tab 管理规范

操作完成后及时关闭自己新建的临时 tab（保留必要登录页即可）：

```bash
bb-browser tab list                  # 列出所有 tab 及 tabId
bb-browser open <url>                # 新建 tab
bb-browser goto <url> --tab <tabId>  # 在指定 tab 内跳转
bb-browser close --tab <tabId>       # 关闭指定 tab
```

## 命令速查

### 导航与快照

```bash
bb-browser open <url>
bb-browser goto <url> --tab <tabId>
bb-browser back --tab <tabId>
bb-browser forward --tab <tabId>
bb-browser reload --tab <tabId>
bb-browser close --tab <tabId>

bb-browser snap -i --tab <tabId>             # 只显示可交互元素（推荐）
bb-browser snap -c --tab <tabId>             # 移除空结构节点
bb-browser snap -d 3 --tab <tabId>           # 限制树深度
bb-browser snap -s ".main" --tab <tabId>     # 限定 CSS 选择器范围
bb-browser snap --json --tab <tabId>         # JSON 输出
```

### 元素交互与信息提取

```bash
bb-browser click @5 --tab <tabId>
bb-browser hover @5 --tab <tabId>
bb-browser fill @3 "text" --tab <tabId>
bb-browser type @3 "text" --tab <tabId>
bb-browser select @4 "option" --tab <tabId>
bb-browser press Enter --tab <tabId>
bb-browser scroll down 800 --tab <tabId>

bb-browser get text @5 --tab <tabId>
bb-browser get url --tab <tabId>
bb-browser get title --tab <tabId>
bb-browser screenshot path.png --tab <tabId>
bb-browser eval "document.body.innerText.slice(0, 3000)" --tab <tabId>
```

### 网络与调试

```bash
bb-browser network requests --tab <tabId> --filter "api" --json
bb-browser cookies --tab <tabId> --filter "session"
bb-browser console --tab <tabId>
bb-browser errors --tab <tabId>
bb-browser trace start --tab <tabId>
bb-browser trace events --type request --tab <tabId>
bb-browser trace body <requestId>
bb-browser trace stop
```

更多参考：
- [references/fetch-and-network.md](references/fetch-and-network.md)
- [references/snapshot-refs.md](references/snapshot-refs.md)

## 全局选项

```bash
--json               # 以 JSON 格式输出
--jq <expr>          # 对 JSON 输出应用 jq 过滤
--tab <tabId>        # 指定操作的标签页 ID
--port <n>           # 指定已有 Chrome CDP 端口
```
