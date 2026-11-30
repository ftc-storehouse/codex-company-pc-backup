# ats-resume-builder

[![CI](https://github.com/lonelydoctor/ats-resume-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/lonelydoctor/ats-resume-builder/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![Local first](https://img.shields.io/badge/local--first-no%20telemetry-16a34a.svg)](https://github.com/lonelydoctor/ats-resume-builder)

> Standalone-ready module from the [CareerKit-CN](https://github.com/lonelydoctor/CareerKit-CN) suite — the **build** step.

Generate an ATS-friendly resume from scratch, or optimize one you already have. The skill produces a structured **ResumeIR** JSON intermediate, a diagnostic report, an application-acceptability check from the HR first-screen perspective, and a rewritten resume, then exports polished **DOCX / PDF / HTML** files locally — no remote rendering service. It also manages multiple resume versions so you can save, rename, compare, and roll back as you tailor a resume for different roles.

**Who it's for:** job seekers who want a clean, single-column, ATS-parseable resume and the ability to maintain several tailored versions.

## Quick Start

```bash
git clone https://github.com/lonelydoctor/ats-resume-builder.git
cd ats-resume-builder
python3 -m pip install -r requirements.txt
python3 scripts/render_resume.py \
  --resume-ir assets/examples/en-US-software-engineer.json \
  --output-formats html \
  --output-dir ./out
```

## Install

From this folder (Python 3.9+):

```bash
python3 -m pip install -r requirements.txt
```

Dependencies are pure-Python and local: `pdfplumber` (parse uploaded PDFs), `python-docx` (DOCX export), `reportlab` (PDF export).

## Example

Render a ResumeIR JSON to DOCX + PDF using one of the built-in examples:

```bash
python3 scripts/render_resume.py \
  --resume-ir assets/examples/en-US-software-engineer.json \
  --output-formats docx,pdf \
  --output-dir ./out
```

List the available styles, or manage versions:

```bash
python3 scripts/render_resume.py --list-templates
python3 scripts/version_manager.py compare --version1 v1 --version2 v2
```

## Inputs & outputs

**Inputs**
- Target role (`target_title` / `target_level`) + recent work history, **or** an uploaded `PDF` / `DOCX` / `TXT` / `MD` resume
- Optional: a job description (JD), language (`zh-CN` / `en-US`), industry, template id

**Outputs**
- **ResumeIR JSON** — the canonical intermediate format ([schema](references/resumeir-schema.md))
- **Diagnostic report** — issues + severity + suggestions ([spec](references/diagnostic-report-spec.md))
- **Application acceptability** — whether the resume is ready to submit, needs fixes, or should not be submitted yet, based on title fit, years/location/contact clarity, work authorization or availability where relevant, and market-taboo personal information
- **Rewritten resume** (plain-text preview)
- **Exported files** — `DOCX` / `PDF` / `HTML`, generated on demand by `render_resume.py`

## Key files

| Path | Purpose |
| --- | --- |
| [`SKILL.md`](SKILL.md) | Coze skill manifest |
| [`scripts/render_resume.py`](scripts/render_resume.py) | Local DOCX/PDF/HTML export (`--resume-ir`, `--output-formats`, `--output-dir`, `--file-name`, `--list-templates`) |
| [`scripts/version_manager.py`](scripts/version_manager.py) | Version `save` / `rename` / `compare` / `rollback` / `list` / `delete` |
| [`scripts/parse_resume.py`](scripts/parse_resume.py) | Extract text from PDF/DOCX/TXT/MD |
| [`references/resumeir-schema.md`](references/resumeir-schema.md) | ResumeIR.v1 schema |
| [`references/diagnostic-report-spec.md`](references/diagnostic-report-spec.md) | Diagnostic report format |

## Known limitations

- **Chinese PDF works out of the box.** `render_resume.py` uses reportlab's built-in CJK font (`STSong-Light`) — no system font or system libraries required, pure `pip`. If `reportlab` is missing, it falls back to a print-optimized **HTML** you can save as PDF from any browser (`Ctrl/Cmd + P`). DOCX export always works.
- **Image / scanned PDFs can't be parsed.** If `parse_resume.py` returns an error, paste the resume text instead.
- **No content is invented.** Missing fields are filled with `【占位符】` placeholders and surfaced in a short "to-complete" checklist. Work authorization, availability, salary, education, metrics, and company history must stay blank or placeholder-backed unless the user provides them.

## On Coze

This folder is a self-contained Coze skill; upload it (or its [`SKILL.md`](SKILL.md)) to the platform, or run the scripts standalone as shown above.

---

### 中文说明

ATS 友好简历的**生成 / 优化 / 导出 / 版本管理**技能。从零创建或基于上传简历优化，产出 ResumeIR JSON + 诊断报告 + 投递可接受性结论 + 改写后的简历，并可本地导出 DOCX/PDF/HTML（纯 Python，无外部服务）。投递可接受性会从 HR 首筛视角检查岗位标题、年限、地点、联系方式、工作授权/到岗时间，以及照片、年龄、婚育等目标市场禁忌信息。注意：技能内容面向中国求职市场，以中文输出；导出 PDF 若系统无中文字体会自动回退为可打印的 HTML，DOCX 始终可用。
