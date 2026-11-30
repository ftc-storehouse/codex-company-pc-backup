# 英文简历规范（en-resume-conventions）

当 `meta.language` 为 `en-US`（或用户要求英文/双语简历）时，套用本规范，让 `en_ats_a4_v1` 基座产出符合英文招聘市场习惯的简历。本规范只约束**英文版**；中文版仍遵循各自习惯（如中文简历可写城市、可单页或双页）。

## 1. 核心红线（与中文市场的关键差异）

英文简历（尤其面向欧美/外企/远程岗位）**不要**包含以下信息，否则可能触发反歧视合规问题被直接筛除：

- ❌ 照片 / 头像（photo / headshot）
- ❌ 年龄、出生日期（age / date of birth）
- ❌ 性别、婚姻状况、家庭情况（gender / marital status / family）
- ❌ 民族、宗教、国籍（除非岗位要求工作签证状态）
- ❌ 身份证号、完整家庭住址（只写城市 + 国家即可，如 `Shanghai, China`）
- ❌ 手写签名、"Curriculum Vitae" 大标题（正文不需要标题，姓名即标题）

> 例外：学术界 CV（科研、教职）允许更长、可含出版物/获奖，不受"1 页"约束；本规范针对**业界求职简历（resume）**。

## 2. 篇幅与排版

- **1 页优先**：< 10 年经验一律压到 1 页；资深/管理岗最多 2 页，且第 2 页要有实质内容。
- **单栏、无表格、无文本框、无图标**（与中文 ATS 规范一致，机审友好）。
- 联系信息一行即可：`Name · City, Country · email · phone · linkedin.com/in/...`。
- 区块顺序（业界通用）：Summary → Skills → Experience → Projects →
  Education → Certifications → Languages。应届生可把 Education 提到 Experience 之前。
- 字体用标准无衬线（Arial/Calibri/Helvetica）；本脚本 HTML/PDF 已内置安全字体栈，无需额外指定。

## 3. 日期格式：MMM YYYY

英文简历统一用 **`MMM YYYY`** 月份缩写格式，不要用纯数字 `2021-06`（易被误读为日/月）：

| 中文/IR 原始 | 英文展示 |
|---|---|
| `2021-06` | `Jun 2021` |
| `2019-03` – `2021-05` | `Mar 2019 – May 2021` |
| `present` | `Present` |

月份缩写表：`Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec`。
生成英文 ResumeIR 时，可在写正文前把 `start`/`end` 转换为该格式（IR 里仍可保留 `YYYY-MM` 原值，渲染层按语言转换）。

## 4. Bullet 写法：动词开头 + 量化结果

每条 bullet 结构：**Action verb (过去式) + what + how + quantified result**。

- ❌ `Responsible for data analysis and reports`（弱动词、无结果）
- ✅ `Analyzed user behavior with SQL and A/B tests, lifting DAU by 20%`
- 一律用**过去式**（现职可用一般现在时，但保持全篇一致）。
- 不用第一人称代词（"I"），直接以动词开头。
- 量化优先：百分比、金额、规模、时间、排名。无真实数据时用 `【metric】` 占位并进补充清单，**绝不编造数字**。

### Action verb 库（按类型选用，避免重复同一个动词）

- **Leadership / 推动**：Led, Directed, Spearheaded, Drove, Oversaw, Coordinated, Orchestrated, Championed
- **Build / 从零搭建**：Built, Designed, Developed, Launched, Established, Architected, Created, Implemented
- **Improve / 优化**：Improved, Optimized, Streamlined, Accelerated, Reduced, Increased, Boosted, Enhanced, Refined
- **Analyze / 分析**：Analyzed, Evaluated, Researched, Identified, Quantified, Forecasted, Modeled, Diagnosed
- **Deliver / 交付**：Delivered, Shipped, Executed, Completed, Achieved, Exceeded, Resolved
- **Collaborate / 协作**：Partnered, Collaborated, Negotiated, Aligned, Facilitated, Mentored, Trained
- **Own / 负责（替代弱词 "responsible for"）**：Owned, Managed, Maintained, Administered

> 避免弱表达：`responsible for` / `worked on` / `helped with` / `participated in` → 换成上面的强动词。

## 5. Summary（开头摘要）

2–3 行，定位 + 年限 + 1–2 个标志性量化成果，对齐目标岗位关键词。例：
`Senior Product Manager with 6 years driving data-informed growth; shipped products to 10M+ users and lifted conversion 18%.`

## 6. 拼写与一致性

- 全篇统一**美式或英式**拼写（如 optimize/optimise 二选一）。
- 专有名词、产品名、技术栈大小写规范（如 `SQL`, `A/B test`, `JavaScript`, `GitHub`）。
- 句末标点：bullet 可统一不加句号或统一加，保持一致即可。

## 7. 与本技能渲染脚本的衔接

- `scripts/render_resume.py` 按 `meta.language` 自动选用英文区块标题（Summary / Experience / Education …）。
- 把上面"日期格式 / 强动词 / 去隐私字段"在生成 **英文 ResumeIR** 时落地，渲染层即按 `en_ats_a4_v1` 输出。
- 双语简历：分别生成 `zh-CN` 与 `en-US` 两份 ResumeIR、各存为一个版本，不要在同一份里混排两种语言。
