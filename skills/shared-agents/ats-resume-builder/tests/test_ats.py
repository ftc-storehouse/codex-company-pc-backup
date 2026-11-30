#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ats-resume-builder 冒烟测试（pytest）。
覆盖：解析、本地导出（DOCX + PDF/HTML 降级阶梯）、模板列出、版本管理 save/list。
如果运行在 CareerKit-CN 母仓库布局中，也会额外检查 parse_resume.py 与 shared/ 规范源一致。
运行：pytest tests/
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
REPO = SKILL.parent.parent
SCRIPTS = SKILL / "scripts"

SAMPLE_IR = {
    "meta": {"version": "1.0", "language": "zh-CN", "locale": "zh-CN"},
    "basics": {"name": "测试用户", "phone": "138-0000-0000", "email": "t@example.com",
               "target_title": "产品经理"},
    "summary": "5 年产品经验，数据驱动。",
    "skills": {"primary": ["需求分析", "数据分析"], "secondary": ["SQL"]},
    "work": [{"company": "某公司", "title": "产品经理", "start": "2021-06", "end": "present",
              "bullets": ["主导核心改版，使转化率提升 18%"]}],
    "projects": [],
    "education": [{"school": "某大学", "degree": "硕士", "start": "2016-09", "end": "2019-06"}],
}


def _run(args, cwd=None):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=cwd)


def test_list_templates():
    p = _run([str(SCRIPTS / "render_resume.py"), "--list-templates"])
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    ids = [t["template_id"] for t in data["templates"]]
    assert "cn_ats_a4_v1" in ids


def test_parse_txt(tmp_path):
    f = tmp_path / "r.txt"
    f.write_text("张三\n电话138xxxx\n3年Java开发经验\n2020-2023 某公司 后端工程师", encoding="utf-8")
    p = _run([str(SCRIPTS / "parse_resume.py"), str(f)])
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["success"] and out["format"] == "txt" and "Java" in out["text"]


def test_parse_missing_file_exit_code():
    p = _run([str(SCRIPTS / "parse_resume.py"), "/no/such/file.pdf"])
    assert p.returncode != 0
    assert json.loads(p.stdout)["exit_code"] == 5


def test_render_docx(tmp_path):
    ir = tmp_path / "ir.json"
    ir.write_text(json.dumps(SAMPLE_IR, ensure_ascii=False), encoding="utf-8")
    p = _run([str(SCRIPTS / "render_resume.py"), "--resume-ir", str(ir),
              "--output-formats", "docx", "--output-dir", str(tmp_path), "--file-name", "out"])
    assert p.returncode == 0, p.stderr
    docx = tmp_path / "out.docx"
    assert docx.exists() and docx.read_bytes()[:2] == b"PK"  # DOCX 是 zip


def test_render_pdf_ladder(tmp_path):
    """PDF 优先 reportlab 直出；缺依赖时降级为 HTML —— 任一产物都算通过，且绝不报错。"""
    ir = tmp_path / "ir.json"
    ir.write_text(json.dumps(SAMPLE_IR, ensure_ascii=False), encoding="utf-8")
    p = _run([str(SCRIPTS / "render_resume.py"), "--resume-ir", str(ir),
              "--output-formats", "pdf", "--output-dir", str(tmp_path), "--file-name", "out"])
    assert p.returncode == 0, p.stderr
    pdf, html = tmp_path / "out.pdf", tmp_path / "out.html"
    assert pdf.exists() or html.exists()
    if pdf.exists():
        assert pdf.read_bytes()[:5] == b"%PDF-"


def test_render_pdf_html_no_duplicate(tmp_path, monkeypatch):
    """当 PDF 走 HTML 兜底、同时又显式请求 html 时，同名 .html 不应在 files 里重复出现。
    强制 build_pdf 返回 False（模拟缺 reportlab）以稳定触发兜底路径。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location("render_resume", SCRIPTS / "render_resume.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    monkeypatch.setattr(mod, "build_pdf", lambda ir, p: False)
    result = mod.render(SAMPLE_IR, ["pdf", "html"], "dup", str(tmp_path))

    html_files = [f for f in result["files"] if f.endswith(".html")]
    assert len(html_files) == 1, f"HTML 不应重复登记：{result['files']}"
    assert len(result["files"]) == len(set(result["files"])), f"产物列表含重复项：{result['files']}"
    assert (tmp_path / "dup.html").exists()


def test_version_save_and_list(tmp_path):
    ir = tmp_path / "ir.json"
    ir.write_text(json.dumps(SAMPLE_IR, ensure_ascii=False), encoding="utf-8")
    save = _run([str(SCRIPTS / "version_manager.py"), "save",
                 "--version-name", "v1", "--resume-ir", str(ir)], cwd=str(tmp_path))
    assert save.returncode == 0, save.stderr
    assert (tmp_path / ".resume-versions").exists()
    lst = _run([str(SCRIPTS / "version_manager.py"), "list"], cwd=str(tmp_path))
    assert lst.returncode == 0, lst.stderr
    assert "v1" in (lst.stdout + lst.stderr)


def test_parser_synced_with_shared():
    """母仓库布局下检查共享解析器一致；standalone 仓库中跳过。"""
    if not (REPO / "shared" / "resume_io" / "parse_resume.py").exists():
        pytest.skip("Standalone repo layout: shared/ canonical parser is not present.")
    if not (REPO / "skills" / "resume-optimizer" / "scripts" / "parse_resume.py").exists():
        pytest.skip("Standalone repo layout: resume-optimizer parser copy is not present.")
    canon = (REPO / "shared" / "resume_io" / "parse_resume.py").read_bytes()
    ats = (REPO / "skills" / "ats-resume-builder" / "scripts" / "parse_resume.py").read_bytes()
    opt = (REPO / "skills" / "resume-optimizer" / "scripts" / "parse_resume.py").read_bytes()
    assert ats == canon, "ats 的 parse_resume.py 与 shared/ 不一致，请在母仓库运行 python3 tools/sync_shared.py"
    assert opt == canon, "resume-optimizer 的 parse_resume.py 与 shared/ 不一致，请在母仓库运行 python3 tools/sync_shared.py"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
