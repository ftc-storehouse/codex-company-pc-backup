#!/usr/bin/env python3
"""
版本管理脚本
支持简历版本的保存、命名、对比和回滚
"""

import sys
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
import difflib


VERSION_DIR = Path('.resume-versions')
VERSION_INDEX_FILE = VERSION_DIR / 'index.json'


def ensure_version_dir():
    """确保版本目录存在"""
    VERSION_DIR.mkdir(parents=True, exist_ok=True)


def load_index() -> Dict[str, Any]:
    """加载版本索引"""
    if VERSION_INDEX_FILE.exists():
        with open(VERSION_INDEX_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'versions': []}


def save_index(index: Dict[str, Any]):
    """保存版本索引"""
    ensure_version_dir()
    with open(VERSION_INDEX_FILE, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def get_resume_ir(resume_ir_path: str) -> Dict[str, Any]:
    """加载 ResumeIR"""
    try:
        with open(resume_ir_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"错误：ResumeIR 文件格式错误: {str(e)}", file=sys.stderr)
        sys.exit(1)
    except FileNotFoundError:
        print(f"错误：文件不存在: {resume_ir_path}", file=sys.stderr)
        sys.exit(1)


def save_version(version_name: str, resume_ir: Dict[str, Any]) -> str:
    """
    保存版本

    Args:
        version_name: 版本名称
        resume_ir: ResumeIR 对象

    Returns:
        版本文件路径
    """
    ensure_version_dir()

    # 检查版本名是否已存在
    index = load_index()
    version_names = [v['name'] for v in index['versions']]
    if version_name in version_names:
        print(f"警告：版本名 '{version_name}' 已存在，将覆盖旧版本", file=sys.stderr)

    # 保存版本文件
    version_file = VERSION_DIR / f"{version_name}.json"
    with open(version_file, 'w', encoding='utf-8') as f:
        json.dump(resume_ir, f, ensure_ascii=False, indent=2)

    # 更新索引
    timestamp = datetime.now().isoformat()

    # 如果版本已存在，更新记录；否则添加新记录
    existing_version = next((v for v in index['versions'] if v['name'] == version_name), None)
    if existing_version:
        existing_version['timestamp'] = timestamp
        existing_version['file'] = str(version_file)
    else:
        index['versions'].append({
            'name': version_name,
            'timestamp': timestamp,
            'file': str(version_file)
        })

    # 按时间戳排序（最新的在前）
    index['versions'].sort(key=lambda x: x['timestamp'], reverse=True)

    save_index(index)

    return str(version_file)


def rename_version(old_name: str, new_name: str):
    """重命名版本"""
    index = load_index()
    version = next((v for v in index['versions'] if v['name'] == old_name), None)

    if not version:
        print(f"错误：版本 '{old_name}' 不存在", file=sys.stderr)
        sys.exit(1)

    # 检查新名称是否已存在
    if next((v for v in index['versions'] if v['name'] == new_name), None):
        print(f"错误：版本名 '{new_name}' 已存在", file=sys.stderr)
        sys.exit(1)

    # 重命名文件
    old_file = Path(version['file'])
    new_file = VERSION_DIR / f"{new_name}.json"
    old_file.rename(new_file)

    # 更新索引
    version['name'] = new_name
    version['file'] = str(new_file)

    save_index(index)

    print(f"✓ 版本已重命名: {old_name} → {new_name}")


def load_version(version_name: str) -> Dict[str, Any]:
    """加载指定版本"""
    index = load_index()
    version = next((v for v in index['versions'] if v['name'] == version_name), None)

    if not version:
        print(f"错误：版本 '{version_name}' 不存在", file=sys.stderr)
        sys.exit(1)

    with open(version['file'], 'r', encoding='utf-8') as f:
        return json.load(f)


def compare_versions(version1_name: str, version2_name: str):
    """
    对比两个版本

    输出主要差异：
    - 基本信息
    - 个人简介
    - 技能
    - 工作经历
    - 教育经历
    """
    v1 = load_version(version1_name)
    v2 = load_version(version2_name)

    print(f"\n{'='*60}")
    print(f"版本对比: {version1_name} vs {version2_name}")
    print(f"{'='*60}\n")

    # 对比基本信息
    print("【基本信息】")
    basics_fields = ['name', 'phone', 'email', 'city', 'target_title', 'target_level']
    for field in basics_fields:
        v1_val = v1.get('basics', {}).get(field, '')
        v2_val = v2.get('basics', {}).get(field, '')
        if v1_val != v2_val:
            print(f"  {field}:")
            print(f"    {version1_name}: {v1_val or '(空)'}")
            print(f"    {version2_name}: {v2_val or '(空)'}")

    # 对比个人简介
    v1_summary = v1.get('summary', '')
    v2_summary = v2.get('summary', '')
    if v1_summary != v2_summary:
        print("\n【个人简介】")
        print(f"  {version1_name}: {v1_summary or '(空)'}")
        print(f"  {version2_name}: {v2_summary or '(空)'}")

    # 对比技能
    v1_primary = v1.get('skills', {}).get('primary', [])
    v2_primary = v2.get('skills', {}).get('primary', [])
    if v1_primary != v2_primary:
        print("\n【技能 - Primary】")
        print(f"  {version1_name}: {v1_primary}")
        print(f"  {version2_name}: {v2_primary}")

        # 找出新增和删除的技能
        added = set(v2_primary) - set(v1_primary)
        removed = set(v1_primary) - set(v2_primary)
        if added:
            print(f"  新增: {list(added)}")
        if removed:
            print(f"  删除: {list(removed)}")

    # 对比工作经历
    print("\n【工作经历】")
    v1_work = v1.get('work', [])
    v2_work = v2.get('work', [])

    # 找出差异
    max_len = max(len(v1_work), len(v2_work))
    for i in range(max_len):
        if i < len(v1_work) and i < len(v2_work):
            # 对比同一段工作经历
            w1 = v1_work[i]
            w2 = v2_work[i]

            if w1.get('company') != w2.get('company'):
                print(f"  第 {i+1} 段：")
                print(f"    {version1_name}: {w1.get('company', '')} - {w1.get('title', '')}")
                print(f"    {version2_name}: {w2.get('company', '')} - {w2.get('title', '')}")

                # 对比 bullets
                bullets1 = w1.get('bullets', [])
                bullets2 = w2.get('bullets', [])

                if bullets1 != bullets2:
                    for j in range(max(len(bullets1), len(bullets2))):
                        if j < len(bullets1) and j < len(bullets2):
                            if bullets1[j] != bullets2[j]:
                                print(f"      Bullet {j+1}:")
                                print(f"        {version1_name}: {bullets1[j][:80]}...")
                                print(f"        {version2_name}: {bullets2[j][:80]}...")
                        elif j < len(bullets1):
                            print(f"      Bullet {j+1} ({version1_name}): {bullets1[j][:80]}...")
                        else:
                            print(f"      Bullet {j+1} ({version2_name}): {bullets2[j][:80]}...")
        elif i < len(v1_work):
            print(f"  第 {i+1} 段 ({version1_name}): {v1_work[i].get('company', '')} - {v1_work[i].get('title', '')}")
        else:
            print(f"  第 {i+1} 段 ({version2_name}): {v2_work[i].get('company', '')} - {v2_work[i].get('title', '')}")

    print(f"\n{'='*60}\n")


def list_versions():
    """列出所有版本"""
    index = load_index()

    if not index['versions']:
        print("当前没有保存的版本")
        return

    print(f"\n{'='*60}")
    print("版本列表")
    print(f"{'='*60}\n")

    for i, version in enumerate(index['versions'], 1):
        name = version['name']
        timestamp = version['timestamp']
        # 格式化时间戳
        dt = datetime.fromisoformat(timestamp)
        formatted_time = dt.strftime('%Y-%m-%d %H:%M:%S')
        print(f"{i}. {name}")
        print(f"   时间: {formatted_time}")
        print()

    print(f"{'='*60}\n")


def delete_version(version_name: str):
    """删除版本"""
    index = load_index()
    version = next((v for v in index['versions'] if v['name'] == version_name), None)

    if not version:
        print(f"错误：版本 '{version_name}' 不存在", file=sys.stderr)
        sys.exit(1)

    # 删除文件
    version_file = Path(version['file'])
    if version_file.exists():
        version_file.unlink()

    # 更新索引
    index['versions'] = [v for v in index['versions'] if v['name'] != version_name]

    save_index(index)

    print(f"✓ 版本已删除: {version_name}")


def main():
    """命令行入口"""
    if len(sys.argv) < 2:
        print("版本管理脚本 - 用法：", file=sys.stderr)
        print("  保存版本: python version_manager.py save --version-name <版本名> --resume-ir <ResumeIR 文件>", file=sys.stderr)
        print("  重命名版本: python version_manager.py rename --old-name <旧版本名> --new-name <新版本名>", file=sys.stderr)
        print("  对比版本: python version_manager.py compare --version1 <版本1> --version2 <版本2>", file=sys.stderr)
        print("  回滚版本: python version_manager.py rollback --version-name <版本名> [--output <输出文件>]", file=sys.stderr)
        print("  列出版本: python version_manager.py list", file=sys.stderr)
        print("  删除版本: python version_manager.py delete --version-name <版本名>", file=sys.stderr)
        sys.exit(1)

    command = sys.argv[1]

    if command == 'save':
        # 解析参数
        version_name = None
        resume_ir_path = None
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == '--version-name' and i + 1 < len(args):
                version_name = args[i + 1]
                i += 2
            elif args[i] == '--resume-ir' and i + 1 < len(args):
                resume_ir_path = args[i + 1]
                i += 2
            else:
                i += 1

        if not version_name:
            print("错误：必须指定 --version-name 参数", file=sys.stderr)
            sys.exit(1)

        if not resume_ir_path:
            print("错误：必须指定 --resume-ir 参数", file=sys.stderr)
            sys.exit(1)

        # 加载并保存版本
        resume_ir = get_resume_ir(resume_ir_path)
        version_file = save_version(version_name, resume_ir)
        print(f"✓ 版本已保存: {version_name} ({version_file})")

    elif command == 'rename':
        old_name = None
        new_name = None
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == '--old-name' and i + 1 < len(args):
                old_name = args[i + 1]
                i += 2
            elif args[i] == '--new-name' and i + 1 < len(args):
                new_name = args[i + 1]
                i += 2
            else:
                i += 1

        if not old_name or not new_name:
            print("错误：必须指定 --old-name 和 --new-name 参数", file=sys.stderr)
            sys.exit(1)

        rename_version(old_name, new_name)

    elif command == 'compare':
        version1 = None
        version2 = None
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == '--version1' and i + 1 < len(args):
                version1 = args[i + 1]
                i += 2
            elif args[i] == '--version2' and i + 1 < len(args):
                version2 = args[i + 1]
                i += 2
            else:
                i += 1

        if not version1 or not version2:
            print("错误：必须指定 --version1 和 --version2 参数", file=sys.stderr)
            sys.exit(1)

        compare_versions(version1, version2)

    elif command == 'rollback':
        version_name = None
        output_file = None
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == '--version-name' and i + 1 < len(args):
                version_name = args[i + 1]
                i += 2
            elif args[i] == '--output' and i + 1 < len(args):
                output_file = args[i + 1]
                i += 2
            else:
                i += 1

        if not version_name:
            print("错误：必须指定 --version-name 参数", file=sys.stderr)
            sys.exit(1)

        # 加载版本
        resume_ir = load_version(version_name)

        # 输出
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(resume_ir, f, ensure_ascii=False, indent=2)
            print(f"✓ 已回滚到版本: {version_name}")
            print(f"  ResumeIR 已保存到: {output_file}")
        else:
            print(json.dumps(resume_ir, ensure_ascii=False, indent=2))

    elif command == 'list':
        list_versions()

    elif command == 'delete':
        version_name = None
        args = sys.argv[2:]
        i = 0
        while i < len(args):
            if args[i] == '--version-name' and i + 1 < len(args):
                version_name = args[i + 1]
                i += 2
            else:
                i += 1

        if not version_name:
            print("错误：必须指定 --version-name 参数", file=sys.stderr)
            sys.exit(1)

        delete_version(version_name)

    else:
        print(f"错误：未知命令 '{command}'", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
