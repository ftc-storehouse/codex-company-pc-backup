# SIM-RIG 项目参考

## 从哪里取证

- [SIM-RIG-2027 项目知识库](https://wcnlrn18bawu.feishu.cn/wiki/MNjGwyeKriQO3RkAOpBcXB4JnWh) 是项目入口，分项目管理、子系统和支线任务。用于查所属模块和任务位置。
- [项目管理](https://wcnlrn18bawu.feishu.cn/wiki/GPlUwqKNPiVwgzkYkWac4UPRn6b) 汇总任务与模块文档索引。[项目基线](https://wcnlrn18bawu.feishu.cn/wiki/QFVEwMJ3RiB6a4kGfaFcMH5rnlh) 给目标、工作清单、里程碑和约束。[变更记录](https://wcnlrn18bawu.feishu.cn/wiki/JJPMwdxQDiMuPOksbeJciBAxntd) 提供历史链路，引用时查生效、暂定或作废状态与日期。
- 五个模块的评估索引负责导航和结论回填。进入相应模块的开发记录找过程，进测试记录找验收和证据，进技术资料汇总找比较对象和资料依据。具体任务的验收条件优先从任务原文取。

| 模块 | 模块概览 | 评估索引 |
| --- | --- | --- |
| A方向盘 | [A方向盘](https://wcnlrn18bawu.feishu.cn/wiki/InM3wTVd3i838rkHJA2cfVadnfb) | [A方向盘 评估记录](https://wcnlrn18bawu.feishu.cn/docx/VjjLdFrF1o88anxxZCmcuaSsn0c) |
| B基座 | [B基座](https://wcnlrn18bawu.feishu.cn/wiki/DghAw1MVGiwPmtkgOlzc3kepnGf) | [B基座 评估记录](https://wcnlrn18bawu.feishu.cn/docx/AXBIdxI8XoZZmpxgOlkcTWJcnBh) |
| C动态平台 | [C动态平台](https://wcnlrn18bawu.feishu.cn/wiki/SwnywwcEFim8XJkmDsAclHLtnIf) | [C动态平台 评估记录](https://wcnlrn18bawu.feishu.cn/docx/MwzSdWbnSohZqsx7NqycetHdnlb) |
| D外设 | [D外设](https://wcnlrn18bawu.feishu.cn/wiki/TNm9w2oXDiKqWXkNg2Lcq8jznWb) | [D外设 评估记录](https://wcnlrn18bawu.feishu.cn/docx/BZqWdUNz5ocuQbxwayxcLnX8nMp) |
| SimHub集成 | [SimHub集成](https://wcnlrn18bawu.feishu.cn/wiki/TKxYwa4Rvif6ifk72AzcnWXqn54) | [SimHub集成 评估记录](https://wcnlrn18bawu.feishu.cn/docx/Pm89drX9HoPMlAxarIvciKxVn2d) |

## 参考哪一份

| 写作场景 | 看什么 |
| --- | --- |
| 正式评估与交付 | [评估结果：A方向盘 SimHub 屏幕接入](https://wcnlrn18bawu.feishu.cn/wiki/PjXZwES9ziIDnIk74Xec1HZHnpc) 展示四段式结构、短结论、实测条件对照和 A1～A6 状态。对应 [原任务](https://wcnlrn18bawu.feishu.cn/wiki/Ax3TwJSwzi1p4FkozM4cwg6qnqb)。 |
| 硬件排查与性能记录 | [评估结果：验证 CH32V407 能否模拟 VoCore 屏幕](https://wcnlrn18bawu.feishu.cn/wiki/ZhC1wS0WziP4RMkpKCqcLGrTnXf) 展示如何串起现象、对照、定位、修复、复测，并标注不同更新区域的性能。 |
| 工具试用、失败复盘与纯排版 | [评估结果：AI 画 PCB](https://wcnlrn18bawu.feishu.cn/wiki/ON4lwttmFifq9vk4AP1cDat3nMd) 展示多轮记录、停止状态、失败证据、可采用范围和逐项验收。对照 [原文](https://wcnlrn18bawu.feishu.cn/wiki/O0KMwqXEri0Kgak21znckr1jnBf) 可看标题和强调样式的调整。验收条件见 [AI 画 PCB 评估任务](https://wcnlrn18bawu.feishu.cn/wiki/BHevw3OyjiErpPkBI9GcqAgInLg)。 |
| 定版和转交下游 | [B基座 电机选型评估任务](https://wcnlrn18bawu.feishu.cn/wiki/TLfLwWEjRixefFks45kcMhPMncf) 记录主选、备选及路线取舍。[A方向盘 基座兼容性调研](https://wcnlrn18bawu.feishu.cn/wiki/XWaQwudyjijJz9koQVucgvPBnRM) 记录归档结论如何成为后续设计输入。 |

范例用于核对结构和证据粒度。新报告的结论、判定和录入位置以本次任务为准。

## 本地工程与开发过程规范

- 写开发过程的规范见 [development-process.md](development-process.md)。
- A方向盘 DDU35 屏幕固件工程在 `D:\Workspaces\Velbootix_DDU35`。`build.ps1` 生成默认和 `-SimHubNative` 构建，产物在 `build/`，协议约定见 `PROTOCOL.md`，版本与设备参数见 `README.md`。
- `tools/` 下的脚本用途：`usb_smoke.py` 做 USB 冒烟，`usb_soak.py` 做长时间局部更新压力测试，`benchmark_fps.py` 通过固件计数器测实际完成帧数和单次绘制延迟，`simhub_mmf_bridge.py` 是 SimHub MMF 本地桥接，`hid_smoke.py` 检查 HID 接口，`verify_*.py` 校验图像边界、缓冲区和 LCD 轨迹。
- 测试证据放在 `C:\Users\H\Desktop\SIM-RIG\DDU35-test-evidence`，测试记录为同级的 `DDU35-SimHub-test-*.md`。
