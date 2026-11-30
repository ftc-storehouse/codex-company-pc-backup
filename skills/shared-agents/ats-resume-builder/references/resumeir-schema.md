# ResumeIR.v1 Schema

## 概览
ResumeIR (Resume Intermediate Representation) 是简历的标准化中间表示格式，用于统一存储和传递简历信息。所有简历解析、生成和导出操作都基于此 Schema。

## 目录
- [Schema 定义](#schema-定义)
- [字段说明](#字段说明)
- [使用示例](#使用示例)
- [注意事项](#注意事项)

## Schema 定义

```json
{
  "meta": {
    "version": "1.0",
    "language": "zh-CN",
    "locale": "zh-CN"
  },
  "basics": {
    "name": "",
    "phone": "",
    "email": "",
    "city": "",
    "linkedin": "",
    "github": "",
    "website": "",
    "target_title": "",
    "target_level": "",
    "target_industry": "",
    "target_city": "",
    "availability": ""
  },
  "summary": "",
  "skills": {
    "primary": [],
    "secondary": []
  },
  "work": [
    {
      "company": "",
      "title": "",
      "city": "",
      "start": "",
      "end": "",
      "bullets": []
    }
  ],
  "projects": [
    {
      "name": "",
      "role": "",
      "start": "",
      "end": "",
      "context": "",
      "actions": "",
      "impact": ""
    }
  ],
  "education": [
    {
      "school": "",
      "degree": "",
      "major": "",
      "city": "",
      "start": "",
      "end": ""
    }
  ],
  "certifications": [],
  "languages": [],
  "links": []
}
```

## 字段说明

### meta（元数据）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| version | string | 是 | Schema 版本，固定为 "1.0" |
| language | string | 是 | 简历语言，如 "zh-CN"、"en-US" |
| locale | string | 是 | 地区设置，通常与 language 相同 |

### basics（基本信息）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| name | string | 是 | 姓名 |
| phone | string | 否 | 电话号码 |
| email | string | 否 | 邮箱地址 |
| city | string | 否 | 所在城市 |
| linkedin | string | 否 | LinkedIn 链接 |
| github | string | 否 | GitHub 链接 |
| website | string | 否 | 个人网站链接 |
| target_title | string | 否 | 目标岗位（如"产品经理"、"数据分析师"） |
| target_level | string | 否 | 目标级别（如"P6"、"P7"、"资深"、"主管"） |
| target_industry | string | 否 | 目标行业（如"互联网"、"AI"、"数据"） |
| target_city | string | 否 | 目标工作城市 |
| availability | string | 否 | 可入职时间（如"随时"、"1 个月内"） |

### summary（个人简介）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| summary | string | 否 | 个人简介，2-3 句话概括核心优势和目标 |

### skills（技能）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| primary | array | 否 | 主要技能（≤12 个），对应岗位核心要求 |
| secondary | array | 否 | 次要技能，辅助技能 |

### work（工作经历）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| company | string | 是 | 公司名称 |
| title | string | 是 | 职位名称 |
| city | string | 否 | 工作城市 |
| start | string | 是 | 开始时间，格式 "YYYY-MM" 或 "YYYY-MM-DD" |
| end | string | 否 | 结束时间，格式同上，"至今"用 "present" 表示 |
| bullets | array | 是 | 工作要点列表，每个 bullet 为字符串 |

**bullet 写法规范**：
- 必须包含：动作动词 + 任务 + 方法/工具 + 结果（指标）
- 示例："使用 Python 和 SQL 分析用户行为数据，通过 A/B 测试优化产品功能，使日活用户增长 20%"

### projects（项目经历）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| name | string | 是 | 项目名称 |
| role | string | 是 | 项目中的角色 |
| start | string | 否 | 项目开始时间 |
| end | string | 否 | 项目结束时间 |
| context | string | 否 | 项目背景和目标 |
| actions | string | 否 | 采取的行动和实施过程 |
| impact | string | 否 | 项目成果和影响 |

### education（教育经历）
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| school | string | 是 | 学校名称 |
| degree | string | 是 | 学位（如"本科"、"硕士"、"博士"） |
| major | string | 否 | 专业 |
| city | string | 否 | 所在城市 |
| start | string | 是 | 入学时间，格式 "YYYY-MM" |
| end | string | 是 | 毕业时间，格式 "YYYY-MM" |

### certifications（证书）
每个证书为一个对象，包含：
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| name | string | 是 | 证书名称 |
| issuer | string | 否 | 颁发机构 |
| date | string | 否 | 获得日期，格式 "YYYY-MM" |

### languages（语言能力）
每个语言为一个对象，包含：
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| language | string | 是 | 语言名称（如"英语"、"中文"） |
| proficiency | string | 否 | 熟练度（如"母语"、"流利"、"熟练"、"一般"） |

### links（其他链接）
每个链接为一个对象，包含：
| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| name | string | 是 | 链接名称 |
| url | string | 是 | 链接地址 |

## 使用示例

### 完整示例（中文）
```json
{
  "meta": {
    "version": "1.0",
    "language": "zh-CN",
    "locale": "zh-CN"
  },
  "basics": {
    "name": "张三",
    "phone": "138****1234",
    "email": "zhangsan@example.com",
    "city": "北京",
    "linkedin": "linkedin.com/in/zhangsan",
    "github": "github.com/zhangsan",
    "website": "",
    "target_title": "产品经理",
    "target_level": "P7",
    "target_industry": "互联网",
    "target_city": "北京/上海/深圳",
    "availability": "随时"
  },
  "summary": "5 年互联网产品经验，擅长数据驱动产品迭代，主导过 3 个千万级用户产品，具有优秀的数据分析能力和团队协作能力。",
  "skills": {
    "primary": ["产品设计", "需求分析", "项目管理", "数据分析", "SQL", "A/B 测试"],
    "secondary": ["用户研究", "竞品分析", "原型设计", "PRD 文档"]
  },
  "work": [
    {
      "company": "某科技公司",
      "title": "高级产品经理",
      "city": "北京",
      "start": "2021-06",
      "end": "present",
      "bullets": [
        "主导核心产品迭代，通过数据分析和用户调研优化功能，使用户留存率从 30% 提升至 45%",
        "负责跨部门项目管理，协调研发、设计、运营团队，确保项目按时交付，项目成功率提升 20%",
        "设计并实施 A/B 测试方案，通过多维度数据分析，优化转化漏斗，使付费转化率提升 15%"
      ]
    },
    {
      "company": "某互联网公司",
      "title": "产品经理",
      "city": "上海",
      "start": "2019-03",
      "end": "2021-05",
      "bullets": [
        "负责用户增长产品线的需求分析和功能设计，推动用户规模从 100 万增长至 500 万",
        "建立数据埋点体系，通过 SQL 分析用户行为，为产品决策提供数据支持",
        "与运营团队合作设计用户激励体系，提升用户活跃度和粘性"
      ]
    }
  ],
  "projects": [
    {
      "name": "智能推荐系统",
      "role": "产品负责人",
      "start": "2022-01",
      "end": "2022-06",
      "context": "为提升内容分发效率，设计并落地智能推荐系统",
      "actions": "负责需求分析、功能设计、项目管理，协调算法团队和开发团队",
      "impact": "系统上线后，用户点击率提升 35%，时长增加 28%"
    }
  ],
  "education": [
    {
      "school": "清华大学",
      "degree": "硕士",
      "major": "计算机科学与技术",
      "city": "北京",
      "start": "2016-09",
      "end": "2019-06"
    }
  ],
  "certifications": [
    {
      "name": "PMP 项目管理专业人士认证",
      "issuer": "PMI",
      "date": "2021-12"
    }
  ],
  "languages": [
    {
      "language": "中文",
      "proficiency": "母语"
    },
    {
      "language": "英语",
      "proficiency": "流利"
    }
  ],
  "links": []
}
```

## 注意事项

### 占位符规则
- 当信息缺失时，使用 `【占位符】` 替代，不要编造信息
- 示例：`{"company": "【占位符】", "phone": "【占位符】"}`

### 日期格式
- 统一使用 `YYYY-MM` 格式（如 "2021-06"）
- 结束时间为"至今"时使用 `"present"`
- 示例：`"start": "2021-06", "end": "present"`

### 技能限制
- primary 技能最多 12 个，对应岗位核心要求
- 按重要程度排序

### Bullet 质量要求
- 每个 bullet 必须包含：动作动词 + 任务 + 方法/工具 + 结果
- 尽可能量化结果（数字、百分比、金额）
- 避免使用"负责"、"参与"等弱化词
- 使用主动语态，避免被动语态

### ATS 友好性
- 避免使用特殊字符和装饰性符号
- 使用标准字体和格式
- 不使用表格、文本框、图标
- 采用标准段落标题
