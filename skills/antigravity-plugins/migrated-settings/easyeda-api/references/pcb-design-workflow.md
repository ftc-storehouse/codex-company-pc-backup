# PCB 实操与批处理

用于已有 PCB 的布局、局部走线、改层和验收。原理图与设计检查见 [原理图与 PCB 绘制规则](schematic-pcb-design-rules.md)。命令从 Skill 根目录运行，使用现有 Node.js 和已连接的嘉立创 EDA 网关。

## 定位和采集

1. 从用户指定的工程树条目定位 PCB UUID 和关联原理图。打开指定 PCB。`discover` 可列出当前工程和活动文档。多窗口时用 `--window` 绑定具体窗口，必要时同时指定 `--port`。
2. `inspect` 回报启用层、物理叠层和飞线。用 `--capture` 写入一个新的本地 JSON，取得 PCB 源码、器件位置以及焊盘相对板的坐标、网络、几何、实际层、孔信息和快照的 revision。写入文件使用独占创建，选择本轮临时路径。
3. 规划位置或走线前从实际图元和工程规则提取尺寸。示例中的坐标和尺寸仅演示格式。PCB API 和批处理工具以 mil 为单位，1 mm 等于 39.3700787 mil。解析源格式时按相应记录的单位转换。

```text
node scripts/pcb-design.mjs discover
node scripts/pcb-design.mjs inspect --project PROJECT_UUID --board BOARD_NAME --pcb PCB_UUID --capture before.json
```

## 布局与布线

- 从原理图同步 PCB 时先查看 ECO 差异，核对目标板与关联原理图。布局调整可按下面的 `target` 和 `units` 格式提供 `moves`，每项包含当前器件 `id`、`designator`、目标 `x`、`y`，以及按需提供的 `rotation`、`layer`。移动后重新采集焊盘位置，再生成走线批次。
- 先分组规划供电、关键信号和回流，然后连接剩余网络。用采集的实际引脚铜面和图元定位端点，按设计规则对其它网络铜箔、孔、板边、槽与禁布区做间距检查。建模时包含线、圆弧、过孔、焊盘、泪滴和固定铜区。根据焊盘实际层和镀孔状态确定跨层连接。分别检查铜面、钻孔间距和同网贴片焊盘上的钻孔风险。
- 不同铜层的相同 XY 用通孔相连。拓扑密集时分区域先算路径，保留可复用的布线，并为其余网络留通道。短路径或少过孔优先级要服从回流、间距和服务空间。只替换已经有新路径的图元。批次完成后复核局部连通性、间距和铺铜。
- 对适合自动布线的区域，可使用 `pcb_Document.startAutoRouting`，限定 `RoutingNets` 和启用的铜层。通过 `getAutoJobStatus`、`getAutoJobLog` 判断进展和提交状态。连续无进展时先检查作业日志，按需调用 `cancelAutoJob`，核对已提交铜线后改用局部走线。客户端版本与参数见 [PCB_Document](classes/PCB_Document.md) 和 [IPCB_AutoRoutingProps](interfaces/IPCB_AutoRoutingProps.md)。

下面是外层通孔换层的路径示例。连续同层坐标生成走线。不同层的坐标相同才生成过孔。`remove` 可列出同行替换的 `{ "type": "line", "id": "…", "net": "…", "layer": 1 }` 或 `{ "type": "via", "id": "…", "net": "…" }`。把同一批的替换路径和要替换的旧线放在一起。使用快照的路线可以在计划中加上 `baseRevision`，其值为快照的 `revision`。脚本会先核对 PCB 内容，板有变化时重新采集并调整坐标。

```json
{
  "target": { "project": "PROJECT_UUID", "board": "BOARD_NAME", "pcb": "PCB_UUID" },
  "units": "mil",
  "routes": [
    {
      "net": "NET_NAME",
      "width": 8,
      "via": { "drill": 12, "diameter": 24 },
      "path": [[100, 100, 1], [140, 100, 1], [140, 100, 2], [180, 140, 2]]
    }
  ],
  "remove": []
}
```

```text
node scripts/pcb-design.mjs apply --plan route-plan.json
node scripts/pcb-design.mjs apply --plan route-plan.json --write
```

第一条命令预检目标、网络、物理层、锁定状态、替换图元和同位置铜线。第二条命令写入受控命令组，API 返回失败时尝试回滚。预检验证数据及目标，路径间距、端点连通和制造约束由几何检查、DRC 和飞线验收验证。拆分大批次，使每次调用能在桥接时限内完成。桥接超时后先回读活动板和图元状态，确认批次是否落下后再尝试。批处理留在当前编辑器，验收后单独保存。

## 改层与验收

1. 记录原板物理叠层和涉及的铜图元。为被移除层上的信号、平面和连接规划替代路径。处理相关过孔、泪滴和铺铜后再改层。若 API 改层后物理叠层仍残留旧内层，检查图层管理器的物理叠层页。嘉立创 EDA 4.1.105 的实测恢复方式是在同一个尚未应用的图层管理器里切换铜层数再选回目标层数。当逻辑层数已经显示 2 层而物理表残留内层时，实测是选 4 再选回 2。再核对物理表确实仅包含目标铜层、介质和板厚后应用。
2. 重铺铜后复查地连通与回流。对诊断与网表核对使用下方命令。`--layers` 为本次要求的铜层数。将目标板关联原理图的 JSON 网表保存到 `schematic-netlist.json`。多板工程里 PCB 网表的接口可能返回数组，工具只采用与活动 PCB 件号集唯一匹配的条目。匿名网名若因重建而变化，另行比对连接拓扑。完全一致和已确认的等效连接分别报告。
3. `verify` 的 `passed` 表示几何 DRC、飞线、启用层与物理叠层对齐、停用内层残留和所请求的网表对比都通过。验收后保存指定 PCB，回读并重跑检查。确认铺铜、孔槽和关键区域的画面。制造文件和实物测试按交付范围检查。

```text
node scripts/pcb-design.mjs verify --project PROJECT_UUID --board BOARD_NAME --pcb PCB_UUID --layers 2 --schematic-netlist schematic-netlist.json
```

工具以 JSON 输出诊断。退出码 `0` 表示命令成功或所请求的检查通过，`2` 表示有未通过的检查，`1` 表示连接、参数或 API 执行失败。

