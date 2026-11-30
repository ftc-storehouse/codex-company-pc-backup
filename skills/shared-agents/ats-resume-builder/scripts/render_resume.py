#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简历渲染脚本（纯本地，无外部服务依赖）
将 ResumeIR.v1 渲染为 ATS 友好的 DOCX / PDF / HTML。

导出降级阶梯（任何环境都能产出可用文件，绝不崩溃）：
  - DOCX：python-docx（单栏、标准标题、无表格/文本框，ATS 友好）
  - PDF ：reportlab + 内置 CJK CID 字体（STSong-Light，纯 pip，无需系统字体/系统库）；缺 reportlab 时回退打印优化 HTML
  - HTML：纯标准库生成，永远可用

用法：
  python render_resume.py --resume-ir resume_ir.json --output-formats docx,pdf [--file-name 张三-产品经理] [--output-dir ./out]
  python render_resume.py --list-templates
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# 用 __file__ 定位自身资源：scripts/ 的上一级即技能根目录。
# 这样无论从任何工作目录调用都能找到 references/、assets/ 等同级资源，不依赖 cwd。
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_SKILL_ROOT = SCRIPT_DIR.parent

# 本地内置样式（不再依赖任何远程 Renderer 服务）
LOCAL_TEMPLATES = [
    {"template_id": "cn_ats_a4_v1", "locale": "zh-CN", "page_size": "A4", "columns": 1,
     "description": "中文 ATS 单栏简历（推荐，机审友好）"},
    {"template_id": "en_ats_a4_v1", "locale": "en-US", "page_size": "A4", "columns": 1,
     "description": "英文 ATS 单栏简历"},
]

SECTION_TITLES = {
    "zh-CN": {"summary": "个人简介", "skills": "专业技能", "work": "工作经历",
              "projects": "项目经历", "education": "教育背景",
              "certifications": "证书", "languages": "语言能力", "links": "其他链接"},
    "en-US": {"summary": "Summary", "skills": "Skills", "work": "Experience",
              "projects": "Projects", "education": "Education",
              "certifications": "Certifications", "languages": "Languages", "links": "Links"},
}

def load_resume_ir(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"错误：ResumeIR 文件格式错误: {e}", file=sys.stderr)
        sys.exit(1)
    except FileNotFoundError:
        print(f"错误：文件不存在: {path}", file=sys.stderr)
        sys.exit(1)


def _register_cjk_font() -> str:
    """注册 reportlab 内置 CJK CID 字体（STSong-Light）。
    无需任何系统字体或系统库，纯 pip 即可在任意平台渲染中文。返回字体名。"""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    name = "STSong-Light"
    try:
        pdfmetrics.getFont(name)
    except KeyError:
        pdfmetrics.registerFont(UnicodeCIDFont(name))
    return name


def _locale(resume_ir: Dict[str, Any]) -> str:
    lang = (resume_ir.get("meta") or {}).get("language", "zh-CN")
    return "en-US" if str(lang).lower().startswith("en") else "zh-CN"


_EN_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fmt_date_token(token: str, locale: str) -> str:
    """en-US：把 ISO 'YYYY-MM'(-DD) 转成英文简历惯用的 'MMM YYYY'（如 2021-06 → Jun 2021）。
    zh-CN、纯年份、或已是 'Jun 2021' 等无法按 ISO 解析的串一律原样返回（幂等、不破坏中文）。"""
    token = (token or "").strip()
    if locale != "en-US" or not token:
        return token
    parts = token.split("-")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        mon = int(parts[1])
        if 1 <= mon <= 12:
            return f"{_EN_MONTHS[mon - 1]} {parts[0]}"
    return token


def _fmt_period(start: str, end: str, locale: str) -> str:
    end = end or ""
    if end.lower() == "present":
        end = "Present" if locale == "en-US" else "至今"
    else:
        end = _fmt_date_token(end, locale)
    start = _fmt_date_token(start or "", locale)
    if start and end:
        return f"{start} – {end}"
    return start or end


def _default_file_name(resume_ir: Dict[str, Any]) -> str:
    basics = resume_ir.get("basics", {})
    name = basics.get("name") or "resume"
    title = basics.get("target_title") or ""
    locale = _locale(resume_ir)
    parts = [p for p in (name, title, locale) if p]
    return "-".join(parts)


# --------------------------------------------------------------------------- #
# DOCX (python-docx)
# --------------------------------------------------------------------------- #
def build_docx(resume_ir: Dict[str, Any], out_path: Path) -> None:
    from docx import Document
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    locale = _locale(resume_ir)
    titles = SECTION_TITLES[locale]
    basics = resume_ir.get("basics", {})

    doc = Document()
    # 收紧默认正文字号，单栏，ATS 友好（无表格/文本框/图标）
    normal = doc.styles["Normal"]
    normal.font.size = Pt(10.5)

    # 头部：姓名 + 目标岗位 + 联系信息
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = h.add_run(basics.get("name") or ("[Name]" if locale == "en-US" else "【姓名】"))
    run.bold = True
    run.font.size = Pt(18)
    if basics.get("target_title"):
        sub = doc.add_paragraph()
        sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub.add_run(basics["target_title"]).font.size = Pt(12)

    contact_bits = [basics.get(k) for k in ("phone", "email", "city", "linkedin", "github", "website")]
    contact = " | ".join([b for b in contact_bits if b])
    if contact:
        c = doc.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.add_run(contact).font.size = Pt(9)

    def section(title: str) -> None:
        p = doc.add_paragraph()
        r = p.add_run(title)
        r.bold = True
        r.font.size = Pt(13)

    # 个人简介
    if resume_ir.get("summary"):
        section(titles["summary"])
        doc.add_paragraph(resume_ir["summary"])

    # 技能
    skills = resume_ir.get("skills") or {}
    primary, secondary = skills.get("primary") or [], skills.get("secondary") or []
    if primary or secondary:
        section(titles["skills"])
        if primary:
            doc.add_paragraph(("核心：" if locale == "zh-CN" else "Core: ") + " · ".join(primary))
        if secondary:
            doc.add_paragraph(("其他：" if locale == "zh-CN" else "Other: ") + " · ".join(secondary))

    # 工作经历
    if resume_ir.get("work"):
        section(titles["work"])
        for w in resume_ir["work"]:
            head = doc.add_paragraph()
            left = f"{w.get('company','')} · {w.get('title','')}".strip(" ·")
            head.add_run(left).bold = True
            period = _fmt_period(w.get("start", ""), w.get("end", ""), locale)
            meta = " · ".join([x for x in (w.get("city", ""), period) if x])
            if meta:
                head.add_run("    " + meta).italic = True
            for b in w.get("bullets") or []:
                doc.add_paragraph(b, style="List Bullet")

    # 项目经历
    if resume_ir.get("projects"):
        section(titles["projects"])
        for pr in resume_ir["projects"]:
            head = doc.add_paragraph()
            head.add_run(f"{pr.get('name','')} · {pr.get('role','')}".strip(" ·")).bold = True
            period = _fmt_period(pr.get("start", ""), pr.get("end", ""), locale)
            if period:
                head.add_run("    " + period).italic = True
            for label_key in ("context", "actions", "impact"):
                if pr.get(label_key):
                    doc.add_paragraph(pr[label_key], style="List Bullet")

    # 教育背景
    if resume_ir.get("education"):
        section(titles["education"])
        for e in resume_ir["education"]:
            line = " · ".join([x for x in (e.get("school", ""), e.get("degree", ""), e.get("major", "")) if x])
            period = _fmt_period(e.get("start", ""), e.get("end", ""), locale)
            p = doc.add_paragraph()
            p.add_run(line).bold = True
            if period:
                p.add_run("    " + period).italic = True

    # 证书 / 语言 / 链接
    certs = resume_ir.get("certifications") or []
    if certs:
        section(titles["certifications"])
        for c in certs:
            if isinstance(c, dict):
                txt = " · ".join([x for x in (c.get("name", ""), c.get("issuer", ""), _fmt_date_token(c.get("date", ""), locale)) if x])
            else:
                txt = str(c)
            doc.add_paragraph(txt, style="List Bullet")

    langs = resume_ir.get("languages") or []
    if langs:
        section(titles["languages"])
        parts = []
        for l in langs:
            if isinstance(l, dict):
                parts.append(" ".join([x for x in (l.get("language", ""), l.get("proficiency", "")) if x]))
            else:
                parts.append(str(l))
        doc.add_paragraph(" | ".join(parts))

    links = resume_ir.get("links") or []
    if links:
        section(titles["links"])
        for ln in links:
            if isinstance(ln, dict):
                doc.add_paragraph(f"{ln.get('name','')}: {ln.get('url','')}".strip(": "), style="List Bullet")
            else:
                doc.add_paragraph(str(ln), style="List Bullet")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


# --------------------------------------------------------------------------- #
# PDF (reportlab + 内置 CJK CID 字体；纯 pip，无需系统字体/系统库)
# --------------------------------------------------------------------------- #
def build_pdf(resume_ir: Dict[str, Any], out_path: Path) -> bool:
    """用 reportlab 生成 PDF。成功返回 True；缺 reportlab 返回 False（交由 HTML 兜底）。"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.lib.enums import TA_CENTER
        from reportlab.platypus import SimpleDocTemplate, Paragraph, HRFlowable
        from reportlab.lib.styles import ParagraphStyle
    except ImportError:
        return False

    font = _register_cjk_font()
    locale = _locale(resume_ir)
    titles = SECTION_TITLES[locale]
    basics = resume_ir.get("basics", {})

    name_st = ParagraphStyle("name", fontName=font, fontSize=18, leading=22, alignment=TA_CENTER)
    sub_st = ParagraphStyle("sub", fontName=font, fontSize=12, leading=16, alignment=TA_CENTER)
    contact_st = ParagraphStyle("contact", fontName=font, fontSize=9, leading=13, alignment=TA_CENTER)
    sec_st = ParagraphStyle("sec", fontName=font, fontSize=13, leading=17, spaceBefore=8, spaceAfter=2)
    row_st = ParagraphStyle("row", fontName=font, fontSize=10.5, leading=15, spaceBefore=2)
    body_st = ParagraphStyle("body", fontName=font, fontSize=10.5, leading=15)
    bullet_st = ParagraphStyle("bullet", fontName=font, fontSize=10.5, leading=15, leftIndent=6 * mm)

    flow: List[Any] = [Paragraph(_esc(basics.get("name") or ("[Name]" if locale == "en-US" else "【姓名】")), name_st)]
    if basics.get("target_title"):
        flow.append(Paragraph(_esc(basics["target_title"]), sub_st))
    contact = " | ".join([b for b in (basics.get(k) for k in
                          ("phone", "email", "city", "linkedin", "github", "website")) if b])
    if contact:
        flow.append(Paragraph(_esc(contact), contact_st))

    def section(t: str) -> None:
        flow.append(Paragraph(_esc(t), sec_st))
        flow.append(HRFlowable(width="100%", thickness=0.6, spaceBefore=1, spaceAfter=3))

    def bullet(s: str) -> None:
        flow.append(Paragraph(_esc(s), bullet_st, bulletText="•"))

    if resume_ir.get("summary"):
        section(titles["summary"]); flow.append(Paragraph(_esc(resume_ir["summary"]), body_st))

    skills = resume_ir.get("skills") or {}
    if skills.get("primary") or skills.get("secondary"):
        section(titles["skills"])
        if skills.get("primary"):
            flow.append(Paragraph(("核心：" if locale == "zh-CN" else "Core: ") + _esc(" · ".join(skills["primary"])), body_st))
        if skills.get("secondary"):
            flow.append(Paragraph(("其他：" if locale == "zh-CN" else "Other: ") + _esc(" · ".join(skills["secondary"])), body_st))

    if resume_ir.get("work"):
        section(titles["work"])
        for w in resume_ir["work"]:
            period = _fmt_period(w.get("start", ""), w.get("end", ""), locale)
            meta = "    ".join([x for x in (f"{w.get('company','')} · {w.get('title','')}".strip(" ·"),
                                            " · ".join([y for y in (w.get("city", ""), period) if y])) if x])
            flow.append(Paragraph(_esc(meta), row_st))
            for b in w.get("bullets") or []:
                bullet(b)

    if resume_ir.get("projects"):
        section(titles["projects"])
        for pr in resume_ir["projects"]:
            period = _fmt_period(pr.get("start", ""), pr.get("end", ""), locale)
            flow.append(Paragraph(_esc(f"{pr.get('name','')} · {pr.get('role','')}    {period}".strip(" ·")), row_st))
            for k in ("context", "actions", "impact"):
                if pr.get(k):
                    bullet(pr[k])

    if resume_ir.get("education"):
        section(titles["education"])
        for e in resume_ir["education"]:
            line = " · ".join([x for x in (e.get("school", ""), e.get("degree", ""), e.get("major", "")) if x])
            period = _fmt_period(e.get("start", ""), e.get("end", ""), locale)
            flow.append(Paragraph(_esc(f"{line}    {period}".strip()), row_st))

    certs = resume_ir.get("certifications") or []
    if certs:
        section(titles["certifications"])
        for c in certs:
            txt = (" · ".join([x for x in (c.get("name", ""), c.get("issuer", ""), _fmt_date_token(c.get("date", ""), locale)) if x])
                   if isinstance(c, dict) else str(c))
            bullet(txt)

    langs = resume_ir.get("languages") or []
    if langs:
        section(titles["languages"])
        parts = []
        for l in langs:
            parts.append(" ".join([x for x in (l.get("language", ""), l.get("proficiency", "")) if x])
                         if isinstance(l, dict) else str(l))
        flow.append(Paragraph(_esc(" | ".join(parts)), body_st))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(out_path), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm,
                      leftMargin=18 * mm, rightMargin=18 * mm).build(flow)
    return True


# --------------------------------------------------------------------------- #
# HTML (标准库；打印友好，作为 PDF 兜底)
# --------------------------------------------------------------------------- #
def _esc(s: Any) -> str:
    return (str(s) if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_html(resume_ir: Dict[str, Any], out_path: Path) -> None:
    locale = _locale(resume_ir)
    titles = SECTION_TITLES[locale]
    basics = resume_ir.get("basics", {})
    font_stack = ('"Calibri","Helvetica Neue",Arial,Georgia,sans-serif' if locale == "en-US"
                  else '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Hiragino Sans GB","WenQuanYi Zen Hei",Arial,Helvetica,sans-serif')
    print_hint = ("提示：用浏览器打开本文件后按 Ctrl/Cmd + P，"
                  "目标选择「另存为 PDF」，边距设为「默认」即可得到 A4 单页简历（打印时本提示会自动隐藏）。"
                  if locale == "zh-CN" else
                  "Tip: open this file in a browser, press Ctrl/Cmd + P, choose “Save as PDF” "
                  "and keep the default margins to get an A4 resume (this banner is hidden when printing).")
    parts: List[str] = []
    parts.append(f"""<!DOCTYPE html><html lang="{locale}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(basics.get('name') or 'Resume')}</title><style>
:root{{--ink:#1a1a1a;--muted:#666;--rule:#2c3e50;--accent:#2c3e50;--paper:#fff}}
*{{box-sizing:border-box}}
@page{{size:A4;margin:16mm}}
html{{background:#ececec}}
body{{font-family:{font_stack};
color:var(--ink);line-height:1.55;font-size:14px;margin:0;padding:24px 12px;-webkit-font-smoothing:antialiased}}
.print-hint{{max-width:820px;margin:0 auto 18px;padding:10px 14px;border:1px solid #d6dbe0;border-left:4px solid var(--accent);
background:#f5f7f9;color:#445;border-radius:4px;font-size:12.5px;line-height:1.5}}
.page{{max-width:820px;margin:0 auto;background:var(--paper);padding:40px 46px;border-radius:4px;
box-shadow:0 1px 4px rgba(0,0,0,.08)}}
header{{text-align:center;margin-bottom:18px}}
h1{{margin:0;font-size:28px;font-weight:700;letter-spacing:.5px}}
.sub{{color:var(--accent);font-size:15px;font-weight:600;margin:6px 0 0}}
.contact{{color:var(--muted);font-size:12.5px;margin-top:8px}}
h2{{font-size:14.5px;font-weight:700;color:var(--accent);text-transform:none;letter-spacing:.3px;
border-bottom:1.5px solid var(--rule);padding-bottom:3px;margin:22px 0 10px}}
section{{margin:0}}
.row{{font-weight:700;font-size:14px;margin-top:10px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}}
.row:first-of-type{{margin-top:0}}
.row .meta{{font-weight:400;color:var(--muted);font-style:normal;font-size:12.5px;white-space:nowrap}}
.skills-line{{margin:4px 0}}
ul{{margin:6px 0 4px;padding-left:20px}} li{{margin:3px 0;line-height:1.5}}
p{{margin:4px 0}}
@media print{{
  html{{background:#fff}}
  body{{padding:0;font-size:11pt}}
  .print-hint{{display:none}}
  .page{{max-width:none;margin:0;padding:0;box-shadow:none;border-radius:0}}
  h2{{margin-top:14px}}
  section,.row,li,h2{{break-inside:avoid;page-break-inside:avoid}}
}}
</style></head><body>""")
    parts.append(f"<div class='print-hint'>{_esc(print_hint)}</div>")
    parts.append("<div class='page'><header>")
    parts.append(f"<h1>{_esc(basics.get('name') or ('[Name]' if locale == 'en-US' else '【姓名】'))}</h1>")
    if basics.get("target_title"):
        parts.append(f"<div class='sub'>{_esc(basics['target_title'])}</div>")
    contact = " | ".join([b for b in (basics.get(k) for k in
                          ("phone", "email", "city", "linkedin", "github", "website")) if b])
    if contact:
        parts.append(f"<div class='contact'>{_esc(contact)}</div>")
    parts.append("</header>")

    if resume_ir.get("summary"):
        parts.append(f"<section><h2>{_esc(titles['summary'])}</h2><p>{_esc(resume_ir['summary'])}</p></section>")

    skills = resume_ir.get("skills") or {}
    if skills.get("primary") or skills.get("secondary"):
        parts.append(f"<section><h2>{_esc(titles['skills'])}</h2>")
        if skills.get("primary"):
            parts.append(f"<p class='skills-line'>{'核心' if locale=='zh-CN' else 'Core'}: {_esc(' · '.join(skills['primary']))}</p>")
        if skills.get("secondary"):
            parts.append(f"<p class='skills-line'>{'其他' if locale=='zh-CN' else 'Other'}: {_esc(' · '.join(skills['secondary']))}</p>")
        parts.append("</section>")

    if resume_ir.get("work"):
        parts.append(f"<section><h2>{_esc(titles['work'])}</h2>")
        for w in resume_ir["work"]:
            period = _fmt_period(w.get("start", ""), w.get("end", ""), locale)
            meta = " · ".join([x for x in (w.get("city", ""), period) if x])
            parts.append(f"<div class='row'><span>{_esc(w.get('company',''))} · {_esc(w.get('title',''))}</span>"
                         f"<span class='meta'>{_esc(meta)}</span></div>")
            bl = "".join(f"<li>{_esc(b)}</li>" for b in (w.get("bullets") or []))
            if bl:
                parts.append(f"<ul>{bl}</ul>")
        parts.append("</section>")

    if resume_ir.get("projects"):
        parts.append(f"<section><h2>{_esc(titles['projects'])}</h2>")
        for pr in resume_ir["projects"]:
            period = _fmt_period(pr.get("start", ""), pr.get("end", ""), locale)
            parts.append(f"<div class='row'><span>{_esc(pr.get('name',''))} · {_esc(pr.get('role',''))}</span>"
                         f"<span class='meta'>{_esc(period)}</span></div>")
            bl = "".join(f"<li>{_esc(pr[k])}</li>" for k in ("context", "actions", "impact") if pr.get(k))
            if bl:
                parts.append(f"<ul>{bl}</ul>")
        parts.append("</section>")

    if resume_ir.get("education"):
        parts.append(f"<section><h2>{_esc(titles['education'])}</h2>")
        for e in resume_ir["education"]:
            line = " · ".join([x for x in (e.get("school", ""), e.get("degree", ""), e.get("major", "")) if x])
            period = _fmt_period(e.get("start", ""), e.get("end", ""), locale)
            parts.append(f"<div class='row'><span>{_esc(line)}</span><span class='meta'>{_esc(period)}</span></div>")
        parts.append("</section>")

    certs = resume_ir.get("certifications") or []
    if certs:
        parts.append(f"<section><h2>{_esc(titles['certifications'])}</h2><ul>")
        for c in certs:
            if isinstance(c, dict):
                txt = " · ".join([x for x in (c.get("name", ""), c.get("issuer", ""), _fmt_date_token(c.get("date", ""), locale)) if x])
            else:
                txt = str(c)
            parts.append(f"<li>{_esc(txt)}</li>")
        parts.append("</ul></section>")

    langs = resume_ir.get("languages") or []
    if langs:
        lparts = []
        for l in langs:
            if isinstance(l, dict):
                lparts.append(" ".join([x for x in (l.get("language", ""), l.get("proficiency", "")) if x]))
            else:
                lparts.append(str(l))
        parts.append(f"<section><h2>{_esc(titles['languages'])}</h2><p>{_esc(' | '.join(lparts))}</p></section>")

    links = resume_ir.get("links") or []
    if links:
        parts.append(f"<section><h2>{_esc(titles['links'])}</h2><ul>")
        for ln in links:
            if isinstance(ln, dict):
                txt = f"{ln.get('name','')}: {ln.get('url','')}".strip(": ")
            else:
                txt = str(ln)
            parts.append(f"<li>{_esc(txt)}</li>")
        parts.append("</ul></section>")

    parts.append("</div></body></html>")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(parts), encoding="utf-8")


# --------------------------------------------------------------------------- #
def list_templates() -> None:
    print(json.dumps({"templates": LOCAL_TEMPLATES}, ensure_ascii=False, indent=2))


def render(resume_ir: Dict[str, Any], output_formats: List[str],
           file_name: Optional[str], output_dir: str,
           skill_root: Optional[str] = None) -> Dict[str, Any]:
    # skill_root 当前用于资源定位（如未来内联模板/字体）；默认用 __file__ 推导，保持向后兼容。
    _ = Path(skill_root).resolve() if skill_root else DEFAULT_SKILL_ROOT
    out_dir = Path(output_dir)
    base = file_name or _default_file_name(resume_ir)
    produced: List[str] = []
    warnings: List[str] = []

    def _add(path: Path) -> None:
        """登记产物并去重：避免 PDF 走 HTML 兜底、同时又显式请求 html 时同名 .html 重复出现。"""
        s = str(path)
        if s not in produced:
            produced.append(s)

    if "docx" in output_formats:
        try:
            p = out_dir / f"{base}.docx"
            build_docx(resume_ir, p)
            _add(p)
        except ImportError:
            warnings.append("未安装 python-docx，已跳过 DOCX（pip install python-docx）")
        except Exception as e:  # noqa: BLE001
            warnings.append(f"DOCX 生成失败：{e}")

    if "pdf" in output_formats:
        p = out_dir / f"{base}.pdf"
        ok = False
        try:
            ok = build_pdf(resume_ir, p)
        except Exception as e:  # noqa: BLE001
            warnings.append(f"PDF 直出失败：{e}")
        if ok:
            _add(p)
        else:
            # 兜底：生成打印优化 HTML，提示浏览器另存为 PDF
            hp = out_dir / f"{base}.html"
            build_html(resume_ir, hp)
            _add(hp)
            warnings.append("未能本地直出 PDF（缺少 reportlab），已生成 HTML：用浏览器打开后 Ctrl+P 选择'另存为 PDF'")

    if "html" in output_formats:
        hp = out_dir / f"{base}.html"
        build_html(resume_ir, hp)
        _add(hp)

    return {"success": bool(produced), "files": produced, "warnings": warnings}


def main() -> None:
    parser = argparse.ArgumentParser(description="简历渲染脚本（本地 DOCX/PDF/HTML，无外部服务）")
    parser.add_argument("--resume-ir", help="ResumeIR JSON 文件路径")
    parser.add_argument("--output-formats", default="docx,pdf", help="逗号分隔，可选 docx,pdf,html（默认 docx,pdf）")
    parser.add_argument("--file-name", help="输出文件名（不含扩展名）")
    parser.add_argument("--output-dir", default=".", help="输出目录（不存在会自动创建）")
    parser.add_argument("--template-id", help="样式提示（兼容保留；本地渲染按 meta.language 决定中英）")
    parser.add_argument("--skill-root", help="技能根目录（用于资源定位；默认按脚本自身位置推导，无需指定）")
    parser.add_argument("--list-templates", action="store_true", help="列出本地可用样式")
    args = parser.parse_args()

    if args.list_templates:
        list_templates()
        return

    if not args.resume_ir:
        parser.error("必须指定 --resume-ir（或用 --list-templates 查看样式）")

    formats = [f.strip() for f in args.output_formats.split(",") if f.strip()]
    valid = {"docx", "pdf", "html"}
    bad = [f for f in formats if f not in valid]
    if bad:
        print(f"错误：不支持的格式 {bad}，支持：{sorted(valid)}", file=sys.stderr)
        sys.exit(1)

    resume_ir = load_resume_ir(args.resume_ir)
    result = render(resume_ir, formats, args.file_name, args.output_dir, skill_root=args.skill_root)

    for w in result["warnings"]:
        print(f"[警告] {w}", file=sys.stderr)
    if not result["files"]:
        print("错误：没有生成任何文件", file=sys.stderr)
        sys.exit(1)
    print("渲染成功，生成的文件：")
    for fp in result["files"]:
        print(f"  - {fp}")


if __name__ == "__main__":
    main()
