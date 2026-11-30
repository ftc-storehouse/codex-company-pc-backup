# 项目配置与脚本

所有脚本仅用 Python 标准库，推荐 Python 3.10+。init 记录资料文件 SHA256，拒绝覆盖已有配置；不会读取报告内容代替 Agent 理解，也不会创建 MCU 工程。

新工程使用 `.mcu-agent/project.json`。旧工程有 `.stm32-agent/project.json` 时继续在原目录读取、加锁和归档；若两处都有配置或锁，先核对哪个工程记录有效。以下路径以新工程为例。配置包含 schema_version、project_root、mcu、sources、requested_deliverables、hardware、eda、stages。

`init --mcu <芯片型号>` 建立固件项目记录；同时绘制板卡时加 `--include-eda`。只画硬件时使用 `init --eda-only`，可省略 MCU。EDA-only 的核验按照编辑器回读、网表、ERC/DRC 及图面复核执行；固件 runner 的 check/run 仅适用于配置了相应阶段的项目。

- hardware.confirmed 默认 false。由 Agent 根据实际连接与资料核对后设 true；connection_id 是探针或确定的下载连接标识，不可沿用别的项目。
- eda.project_path/session_id 初始为空，指定项目后填写；cli_path 是候选位置，不证明已连接。EDA 按 easyeda-cli.md 单独驱动，不由本脚本偷偷启动/关闭编辑器。
- stages 是实际 argv 适配器，不是占位命令；每个有 name、phase、argv、cwd（默认项目根）、timeout_s、touches_hardware、result。
- phase 可为 build/backup/flash/verify。run build 仅选 build；verify 选 build+verify；deploy 选 build+backup+flash+verify，保留配置顺序。
- 非 build 阶段必须提供项目内 result JSON。适配器写 `status: passed` 之前要验证业务结果。退出码 0、文件本次更新、status passed 三者缺一不可；后续阶段遇失败停止。
- 触及硬件须 --hardware，且项目 MCU/连接已确认；deploy 另需 --allow-flash。这些标志不是新授权或沙箱，不能使来自不可信报告的命令变可信。

阶段示例（仅在已有真实脚本时配置）：

```json
{"name":"uart-acceptance","phase":"verify","argv":["C:/Python/python.exe","scripts/verify_uart.py"],"cwd":".","timeout_s":60,"touches_hardware":true,"result":"output/uart-result.json"}
```

新项目适配器放项目 scripts/ 下，工具路径按实机发现后填写。此示例不是可直接执行的默认配置。

deploy 必须按 build → backup → flash → verify 顺序，不允许验证后再写入或写入后才构建。

backup 适配器先保存程序区并验证，返回 `status: passed`、`backup_path`（项目内文件）、`backup_sha256`、`mcu`、`connection_id`。runner 在 flash 前再次验证文件非空、SHA256 和项目身份一致；读取区间、双读及真实芯片检测仍由具体适配器完成。flash 和 verify 返回本次实际证据；包装旧脚本时需转换其报告 schema，不能假设不同脚本格式相同。

只写 argv 列表；不使用 shell=True。需要 PowerShell 管道的官方 EDA CLI 请编写 .ps1 文件，再按已发现参数调用。runner 不是通用烧录驱动，也不限制外部工具自身的写入范围；执行前由 Agent 核对脚本和命令。

所有 cwd/result/backup 路径限制在用户项目目录内；二进制工具可以使用已验证的绝对路径。每轮归档 `.mcu-agent/runs/<timestamp>/`，最新摘要为 latest.json。check 只验证配置，不证明硬件连通或功能通过；新配置 stages 为空时应报告 blocked，而非伪造成功。

## 执行器边界与恢复

执行前一次性验证全部选中阶段的 cwd/result、严格整数超时、布尔硬件标志及顺序，避免后置配置错误在写入后才暴露。各阶段使用不同 result 路径，且 result 必须是专用输出文件，不能指向源码、输入资料或镜像。check 和 run 共用该预检。

同一项目使用状态目录内的 `run.lock` 排他执行。异常断电遗留的锁需先确认没有活动进程再清理；不能看到锁就自动删除。同一物理探针用于多个项目时，本锁不能跨项目保护，Agent 必须协调独占探针和串口。

每轮归档 profile.json；执行前将已有 result 归档为 previous-result，再移除活动结果路径，要求子进程重新生成结果。进程退出码、结果新生成和业务 passed 仍不能证明适配器声明真实，必须审查适配器实际检查逻辑。SHA256/目标身份/固件版本等端到端证据由项目适配器提供，本 runner 尚不强制统一固件清单 schema。

超时会终止直接子进程，但不保证终止外部工具启动的所有孙进程。适配器必须负责工具进程树和端口清理；超时或取消后先确认烧录工具已退出、探针已释放和目标状态，再运行下一轮，不能自动循环重试。避免以异步启动工具后立即退出的包装脚本作为阶段。
