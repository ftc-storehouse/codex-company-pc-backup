#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简历文件解析脚本（PDF / DOCX / TXT / MD）。

说明：在 CareerKit-CN 母仓库中，本文件来自 shared/resume_io/parse_resume.py；
在 standalone 仓库中，它作为本项目的本地解析入口维护。

用法:
    python3 parse_resume.py <file_path>
    python3 parse_resume.py --input-file <file_path>     # 兼容别名
输出:
    JSON: {"text": "...", "format": "pdf|docx|txt", "pages": N, "success": true}
错误时输出 {"error": "...", "exit_code": N} 并以对应退出码结束。
"""

import sys
import json
import os
from pathlib import Path

MAX_FILE_BYTES = 10 * 1024 * 1024   # 10MB 上限，防止超大文件 OOM
MAX_PDF_PAGES = 50                  # 解析页数上限，约束畸形/超长 PDF 的处理工作量


def parse_pdf(file_path: str) -> dict:
    """解析 PDF 文件"""
    try:
        import pdfplumber
    except ImportError:
        return {"error": "缺少依赖: pdfplumber。请安装: pip install pdfplumber>=0.10.0", "exit_code": 2}

    text_parts = []
    page_count = 0
    truncated = False
    try:
        with pdfplumber.open(file_path) as pdf:
            page_count = len(pdf.pages)
            for i, page in enumerate(pdf.pages):
                if i >= MAX_PDF_PAGES:           # 约束工作量，避免畸形 PDF 拖垮进程
                    truncated = True
                    break
                text = page.extract_text()
                if text:
                    text_parts.append(text)
    except Exception as e:
        return {"error": f"PDF解析失败: {str(e)}", "exit_code": 3}

    full_text = "\n".join(text_parts)
    if not full_text.strip():
        return {"error": "PDF内容为空或无法提取文本（可能是扫描件/图片PDF）", "exit_code": 4}

    result = {"text": full_text, "format": "pdf", "pages": page_count, "success": True}
    if truncated:
        result["truncated"] = True
        result["note"] = f"仅解析前 {MAX_PDF_PAGES} 页（共 {page_count} 页）"
    return result


def parse_docx(file_path: str) -> dict:
    """解析 DOCX 文件"""
    try:
        from docx import Document
    except ImportError:
        return {"error": "缺少依赖: python-docx。请安装: pip install python-docx>=1.1.0", "exit_code": 2}

    try:
        doc = Document(file_path)
        paragraphs = []
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)
        # 提取表格内容（读取用户上传文件的表格是允许的；输出/导出阶段才避免表格）
        for table in doc.tables:
            for row in table.rows:
                row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_text:
                    paragraphs.append(" | ".join(row_text))

        full_text = "\n".join(paragraphs)
        if not full_text.strip():
            return {"error": "DOCX内容为空", "exit_code": 4}
        return {"text": full_text, "format": "docx", "paragraphs": len(doc.paragraphs), "success": True}
    except Exception as e:
        return {"error": f"DOCX解析失败: {str(e)}", "exit_code": 3}


def parse_txt(file_path: str) -> dict:
    """解析 TXT / MD 文件"""
    if not os.path.isfile(file_path):
        return {"error": f"文件不存在或不是普通文件: {file_path}", "exit_code": 5}
    try:
        for encoding in ['utf-8', 'gbk', 'gb2312', 'utf-16', 'latin-1']:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return {"text": f.read(), "format": "txt", "encoding": encoding, "success": True}
            except UnicodeDecodeError:
                continue
        return {"error": "无法识别文件编码格式", "exit_code": 4}
    except Exception as e:
        return {"error": f"TXT读取失败: {str(e)}", "exit_code": 3}


def parse_file(file_path: str) -> dict:
    """根据扩展名分发解析；带存在性/类型/大小校验。"""
    if not os.path.isfile(file_path):
        return {"error": f"文件不存在或不是普通文件: {file_path}", "exit_code": 5}
    size = os.path.getsize(file_path)
    if size > MAX_FILE_BYTES:
        return {"error": f"文件过大: {size} bytes，限制 10MB", "exit_code": 6}

    ext = Path(file_path).suffix.lower()
    if ext == '.pdf':
        return parse_pdf(file_path)
    if ext == '.docx':
        return parse_docx(file_path)
    if ext in ('.txt', '.md'):
        return parse_txt(file_path)
    return {"error": f"不支持的文件格式: {ext}，支持: .pdf, .docx, .txt, .md", "exit_code": 7}


def _parse_args(argv):
    """接受位置参数，或 --input-file/-i 别名（与历史用法兼容）。"""
    args = argv[1:]
    i = 0
    while i < len(args):
        if args[i] in ('--input-file', '-i') and i + 1 < len(args):
            return args[i + 1]
        if not args[i].startswith('-'):
            return args[i]
        i += 1
    return None


def main():
    file_path = _parse_args(sys.argv)
    if not file_path:
        print(json.dumps({"error": "用法: python parse_resume.py <file_path>", "exit_code": 1},
                         ensure_ascii=False))
        sys.exit(1)

    result = parse_file(file_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result.get("success") else result.get("exit_code", 1))


if __name__ == "__main__":
    main()
