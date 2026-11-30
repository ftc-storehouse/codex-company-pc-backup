# 嘉立创 CLI

本工作流使用官方 CLI。官方指南：https://github.com/easyeda/easyeda-client-cli/blob/main/cli-for-ai.md

CLI 路径示例 `C:/path/to/lceda-pro.exe` 可通过帮助命令检查当前版本。PowerShell 必须用管道捕获 GUI exe 输出：

```powershell
& 'C:/path/to/lceda-pro.exe' --help 2>&1 | Out-String
& 'C:/path/to/lceda-pro.exe' doctor --help 2>&1 | Out-String
& 'C:/path/to/lceda-pro.exe' doctor 2>&1 | Out-String
& 'C:/path/to/lceda-pro.exe' session list --help 2>&1 | Out-String
& 'C:/path/to/lceda-pro.exe' session list 2>&1 | Out-String
```

`ok:true` 仍可能包含 `connected:false`；空会话不代表已选工程。确认用户指定路径/id，不打开碰巧找到的工程。如果用户已给路径和打开任务，查 open 帮助后执行，否则索取工程。记录 session id、origin、路径与标题。

读取 doc 命令及子命令帮助，逐级查类、方法、枚举、格式签名；不得凭旧资料猜参数。invoke 优先 code-file，代码保存在用户工程内，按帮助传参；代码内断言正确工程和业务结果，调用后读回对象/网络，并验证文件落盘。外层 ok 仅说明代码执行。

排版和图面验收按[原理图与 PCB 看图指南](hardware-layout.md)执行。CLI 可在编辑器直接放置对象；生成原生工程再用 CLI 打开时，也要使用同一套布局标准。用 doc 查当前版本的图页打开、缩放、网表和预览导出接口。回读绝对路径、项目标识以及实际图元，避免同名工程的空页冒充交付页。

原理图：核对真实料号、符号/封装引脚和焊盘映射；按方案建立电源、去耦、复位、BOOT、时钟、下载和外设。核对电压域、有效极性、驱动、保护、连接器方向；确认导线确实接到网络和引脚，而非仅视觉接触。执行可用 ERC，保留错误/豁免；无 API 时说明未执行。

PCB：先确认板框/固定孔/接口位置/层数/制造规则；同步正确网络和封装。优先电源/去耦/晶振/下载/通信/功率回路，按实际设计确定线宽/间距/回流，不套固定数值。CLI 无适用自动布线能力时如实完成可做部分，报告剩余任务，不改用 UI。执行 DRC，检查未布线、短路、铜皮、电源、丝印和机械约束。

保存工程及备份，按任务导出预览/BOM/坐标/网表/Gerber/钻孔等，验证实际文件和设计对应。未授权制造订单不下单。结束只清理本次创建且不需保留的会话；绝不关闭 origin=user 会话，不用 stop/abort 扫掉用户窗口。UI-only 步骤交用户。
