#!/usr/bin/env python3
"""Read-only MCP server for inspecting per-task Codex token usage."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable


SERVER_NAME = "task-token-usage"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18"}
DEFAULT_PROTOCOL = "2025-06-18"


def codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()


def find_state_database() -> Path:
    home = codex_home()

    def version_key(path: Path) -> tuple[int, int]:
        match = re.fullmatch(r"state_(\d+)\.sqlite", path.name)
        version = int(match.group(1)) if match else -1
        return version, path.stat().st_mtime_ns

    candidates = sorted(
        home.glob("state_*.sqlite"),
        key=version_key,
        reverse=True,
    )
    for path in candidates:
        try:
            with sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True) as connection:
                columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(threads)")
                }
            if {"id", "title", "tokens_used"}.issubset(columns):
                return path
        except (OSError, sqlite3.Error):
            continue
    raise RuntimeError(f"在 {home} 中找不到包含任务 token 数据的 state_*.sqlite")


def open_database() -> tuple[sqlite3.Connection, Path, set[str]]:
    database = find_state_database()
    connection = sqlite3.connect(
        f"file:{database.as_posix()}?mode=ro",
        uri=True,
        timeout=3,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(threads)")}
    return connection, database, columns


def column_expression(columns: set[str], names: list[str], fallback: str) -> str:
    for name in names:
        if name in columns:
            if name.endswith("_ms"):
                return name
            if name.endswith("_at"):
                return f"({name} * 1000)"
            return name
    return fallback


def select_fields(columns: set[str]) -> str:
    archived = "archived" if "archived" in columns else "0"
    cwd = "cwd" if "cwd" in columns else "''"
    model = "model" if "model" in columns else "NULL"
    source = "source" if "source" in columns else "NULL"
    rollout_path = "rollout_path" if "rollout_path" in columns else "NULL"
    created_ms = column_expression(columns, ["created_at_ms", "created_at"], "0")
    updated_ms = column_expression(
        columns,
        ["recency_at_ms", "updated_at_ms", "recency_at", "updated_at"],
        "0",
    )
    return f"""
        id,
        COALESCE(NULLIF(title, ''), '(无标题任务)') AS title,
        tokens_used,
        {archived} AS archived,
        {cwd} AS cwd,
        {model} AS model,
        {source} AS source,
        {rollout_path} AS rollout_path,
        {created_ms} AS created_ms,
        {updated_ms} AS updated_ms
    """


def normalize_limit(value: Any, default: int = 30, maximum: int = 500) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        raise ValueError("limit 必须是整数")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("limit 必须是整数") from exc
    if not 1 <= result <= maximum:
        raise ValueError(f"limit 必须在 1 到 {maximum} 之间")
    return result


def load_tasks(
    *,
    limit: int | None,
    include_archived: bool,
    query: str,
    sort_by: str,
    sort_order: str,
) -> tuple[list[dict[str, Any]], Path]:
    order_columns = {
        "tokens": "tokens_used",
        "updated": "updated_ms",
        "created": "created_ms",
        "title": "title COLLATE NOCASE",
    }
    if sort_by not in order_columns:
        raise ValueError("sort_by 只能是 tokens、updated、created 或 title")
    if sort_order not in {"asc", "desc"}:
        raise ValueError("sort_order 只能是 asc 或 desc")

    connection, database, columns = open_database()
    try:
        where: list[str] = []
        parameters: list[Any] = []
        if not include_archived and "archived" in columns:
            where.append("archived = 0")
        if query:
            searchable = ["id", "title"]
            if "cwd" in columns:
                searchable.append("cwd")
            where.append("(" + " OR ".join(f"{name} LIKE ?" for name in searchable) + ")")
            parameters.extend([f"%{query}%"] * len(searchable))

        sql = "SELECT " + select_fields(columns) + " FROM threads"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f" ORDER BY {order_columns[sort_by]} {sort_order.upper()}, id ASC"
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(limit)
        rows = [dict(row) for row in connection.execute(sql, parameters)]
        return rows, database
    finally:
        connection.close()


def load_task(thread_id: str) -> tuple[dict[str, Any], Path]:
    thread_id = thread_id.strip()
    if not thread_id:
        raise ValueError("thread_id 不能为空")
    connection, database, columns = open_database()
    try:
        fields = select_fields(columns)
        exact = connection.execute(
            f"SELECT {fields} FROM threads WHERE id = ?",
            [thread_id],
        ).fetchone()
        if exact:
            return dict(exact), database
        matches = connection.execute(
            f"SELECT {fields} FROM threads WHERE id LIKE ? LIMIT 2",
            [thread_id + "%"],
        ).fetchall()
        if not matches:
            raise ValueError(f"找不到任务 {thread_id}")
        if len(matches) > 1:
            raise ValueError("thread_id 前缀匹配到多个任务，请提供更完整的 ID")
        return dict(matches[0]), database
    finally:
        connection.close()


def is_inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def locate_rollout(task: dict[str, Any]) -> Path | None:
    home = codex_home()
    raw_path = task.get("rollout_path")
    if raw_path:
        candidate = Path(str(raw_path)).expanduser()
        if candidate.exists() and candidate.is_file() and is_inside(candidate, home):
            return candidate
    thread_id = str(task["id"])
    for folder in (home / "sessions", home / "archived_sessions"):
        if not folder.exists():
            continue
        matches = list(folder.rglob(f"*{thread_id}*.jsonl"))
        if matches:
            return max(matches, key=lambda path: path.stat().st_mtime_ns)
    return None


def read_token_breakdown(task: dict[str, Any]) -> dict[str, int] | None:
    rollout = locate_rollout(task)
    if rollout is None:
        return None
    latest: dict[str, int] | None = None
    try:
        with rollout.open("r", encoding="utf-8") as stream:
            for line in stream:
                try:
                    event = json.loads(line)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
                payload = event.get("payload", {})
                if event.get("type") != "event_msg" or payload.get("type") != "token_count":
                    continue
                usage = payload.get("info", {}).get("total_token_usage")
                if isinstance(usage, dict):
                    latest = {
                        key: int(usage.get(key, 0) or 0)
                        for key in (
                            "input_tokens",
                            "cached_input_tokens",
                            "output_tokens",
                            "reasoning_output_tokens",
                            "total_tokens",
                        )
                    }
    except OSError:
        return None
    return latest


def format_tokens(value: int) -> str:
    absolute = abs(value)
    if absolute >= 1_000_000_000:
        compact = f"{value / 1_000_000_000:.2f}B"
    elif absolute >= 1_000_000:
        compact = f"{value / 1_000_000:.2f}M"
    elif absolute >= 1_000:
        compact = f"{value / 1_000:.1f}K"
    else:
        compact = str(value)
    return f"{value:,} ({compact})" if absolute >= 1_000 else f"{value:,}"


def format_time(value: Any) -> str:
    try:
        milliseconds = int(value or 0)
    except (TypeError, ValueError):
        return "-"
    if milliseconds <= 0:
        return "-"
    try:
        return datetime.fromtimestamp(milliseconds / 1000).astimezone().strftime("%Y-%m-%d %H:%M")
    except (OSError, OverflowError, ValueError):
        return "-"


def markdown_cell(value: Any, maximum: int = 80) -> str:
    text = str(value or "-").replace("|", "\\|").replace("\r", " ").replace("\n", " ")
    return text if len(text) <= maximum else text[: maximum - 1] + "…"


def list_task_token_usage(arguments: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    limit = normalize_limit(arguments.get("limit"), default=30)
    include_archived = bool(arguments.get("include_archived", False))
    query = str(arguments.get("query", "") or "").strip()
    sort_by = str(arguments.get("sort_by", "updated") or "updated")
    sort_order = str(arguments.get("sort_order", "desc") or "desc")
    tasks, database = load_tasks(
        limit=limit,
        include_archived=include_archived,
        query=query,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    lines = [
        f"共显示 {len(tasks)} 个任务（数据源：{database.name}）",
        "",
        "| 任务 | Token | 最后更新 | 归档 | 任务 ID |",
        "|---|---:|---|:---:|---|",
    ]
    for task in tasks:
        lines.append(
            "| {title} | {tokens} | {updated} | {archived} | {thread_id} |".format(
                title=markdown_cell(task["title"]),
                tokens=format_tokens(int(task["tokens_used"] or 0)),
                updated=format_time(task["updated_ms"]),
                archived="是" if task["archived"] else "否",
                thread_id=task["id"],
            )
        )
    if not tasks:
        lines.append("| _没有匹配任务_ | - | - | - | - |")
    structured = {
        "database": str(database),
        "count": len(tasks),
        "tasks": [
            {
                "thread_id": task["id"],
                "title": task["title"],
                "tokens_used": int(task["tokens_used"] or 0),
                "updated_at": format_time(task["updated_ms"]),
                "archived": bool(task["archived"]),
                "cwd": task["cwd"],
                "model": task["model"],
            }
            for task in tasks
        ],
    }
    return "\n".join(lines), structured


def get_task_token_usage(arguments: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    task, database = load_task(str(arguments.get("thread_id", "") or ""))
    breakdown = read_token_breakdown(task)
    recorded_total = int(task["tokens_used"] or 0)
    lines = [
        f"# {task['title']}",
        "",
        f"- 任务 ID：`{task['id']}`",
        f"- 累计 Token：**{format_tokens(recorded_total)}**",
        f"- 创建时间：{format_time(task['created_ms'])}",
        f"- 最后更新：{format_time(task['updated_ms'])}",
        f"- 已归档：{'是' if task['archived'] else '否'}",
        f"- 工作目录：`{task['cwd'] or '-'}`",
        f"- 模型：`{task['model'] or '-'}`",
        f"- 数据库：`{database.name}`",
    ]
    if breakdown:
        lines.extend(
            [
                "",
                "Token 明细（来自任务记录中的最后一次累计统计）：",
                "",
                f"- 输入：{format_tokens(breakdown['input_tokens'])}",
                f"- 缓存输入：{format_tokens(breakdown['cached_input_tokens'])}",
                f"- 输出：{format_tokens(breakdown['output_tokens'])}",
                f"- 推理输出：{format_tokens(breakdown['reasoning_output_tokens'])}",
                f"- 合计：{format_tokens(breakdown['total_tokens'])}",
            ]
        )
    else:
        lines.extend(["", "未找到该任务的 token 拆分记录；累计总量仍可从状态库读取。"])
    structured = {
        "database": str(database),
        "thread_id": task["id"],
        "title": task["title"],
        "tokens_used": recorded_total,
        "created_at": format_time(task["created_ms"]),
        "updated_at": format_time(task["updated_ms"]),
        "archived": bool(task["archived"]),
        "cwd": task["cwd"],
        "model": task["model"],
        "breakdown": breakdown,
    }
    return "\n".join(lines), structured


def summarize_task_token_usage(arguments: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    include_archived = bool(arguments.get("include_archived", False))
    query = str(arguments.get("query", "") or "").strip()
    top = normalize_limit(arguments.get("top"), default=10, maximum=100)
    tasks, database = load_tasks(
        limit=None,
        include_archived=include_archived,
        query=query,
        sort_by="tokens",
        sort_order="desc",
    )
    token_values = [int(task["tokens_used"] or 0) for task in tasks]
    total = sum(token_values)
    average = round(total / len(tasks)) if tasks else 0
    median = round(statistics.median(token_values)) if tasks else 0
    lines = [
        f"共统计 {len(tasks)} 个任务（数据源：{database.name}）",
        "",
        f"- Token 总量：**{format_tokens(total)}**",
        f"- 平均每任务：{format_tokens(average)}",
        f"- 中位数：{format_tokens(median)}",
        "",
        f"Token 消耗最高的 {min(top, len(tasks))} 个任务：",
        "",
        "| 排名 | 任务 | Token | 任务 ID |",
        "|---:|---|---:|---|",
    ]
    for index, task in enumerate(tasks[:top], start=1):
        lines.append(
            f"| {index} | {markdown_cell(task['title'])} | "
            f"{format_tokens(int(task['tokens_used'] or 0))} | {task['id']} |"
        )
    if not tasks:
        lines.append("| - | _没有匹配任务_ | - | - |")
    structured = {
        "database": str(database),
        "task_count": len(tasks),
        "total_tokens": total,
        "average_tokens": average,
        "median_tokens": median,
        "top_tasks": [
            {
                "thread_id": task["id"],
                "title": task["title"],
                "tokens_used": int(task["tokens_used"] or 0),
            }
            for task in tasks[:top]
        ],
    }
    return "\n".join(lines), structured


TOOLS = [
    {
        "name": "list_task_token_usage",
        "title": "查看任务 Token 用量",
        "description": "只读列出 Codex 本地任务及每个任务累计消耗的 token。支持标题、ID、工作目录筛选和排序。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 500, "default": 30},
                "include_archived": {"type": "boolean", "default": False},
                "query": {"type": "string", "description": "按任务标题、ID 或工作目录模糊筛选"},
                "sort_by": {
                    "type": "string",
                    "enum": ["tokens", "updated", "created", "title"],
                    "default": "updated",
                },
                "sort_order": {"type": "string", "enum": ["asc", "desc"], "default": "desc"},
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "get_task_token_usage",
        "title": "查看单个任务 Token 明细",
        "description": "只读查看指定 Codex 任务的累计 token，以及输入、缓存输入、输出和推理输出拆分。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "thread_id": {"type": "string", "description": "完整任务 ID 或能唯一匹配的 ID 前缀"}
            },
            "required": ["thread_id"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "summarize_task_token_usage",
        "title": "汇总任务 Token 用量",
        "description": "只读汇总 Codex 任务 token 总量、平均值、中位数，并列出消耗最高的任务。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "top": {"type": "integer", "minimum": 1, "maximum": 100, "default": 10},
                "include_archived": {"type": "boolean", "default": False},
                "query": {"type": "string", "description": "按任务标题、ID 或工作目录模糊筛选"},
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]


HANDLERS: dict[str, Callable[[dict[str, Any]], tuple[str, dict[str, Any]]]] = {
    "list_task_token_usage": list_task_token_usage,
    "get_task_token_usage": get_task_token_usage,
    "summarize_task_token_usage": summarize_task_token_usage,
}


def send(message: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def success(request_id: Any, result: dict[str, Any]) -> None:
    send({"jsonrpc": "2.0", "id": request_id, "result": result})


def failure(request_id: Any, code: int, message: str) -> None:
    send({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def handle_request(request: dict[str, Any]) -> None:
    request_id = request.get("id")
    method = request.get("method")
    if request_id is None:
        return
    if method == "initialize":
        requested = request.get("params", {}).get("protocolVersion")
        protocol = requested if requested in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
        success(
            request_id,
            {
                "protocolVersion": protocol,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": "使用这些只读工具查看 Codex 每个任务的本地 token 累计统计。",
            },
        )
        return
    if method == "ping":
        success(request_id, {})
        return
    if method == "tools/list":
        success(request_id, {"tools": TOOLS})
        return
    if method == "tools/call":
        params = request.get("params", {})
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if name not in HANDLERS:
            failure(request_id, -32602, f"未知工具：{name}")
            return
        if not isinstance(arguments, dict):
            failure(request_id, -32602, "arguments 必须是对象")
            return
        try:
            text, structured = HANDLERS[name](arguments)
            success(
                request_id,
                {
                    "content": [{"type": "text", "text": text}],
                    "structuredContent": structured,
                    "isError": False,
                },
            )
        except (OSError, RuntimeError, sqlite3.Error, ValueError) as exc:
            success(
                request_id,
                {
                    "content": [{"type": "text", "text": f"读取任务 token 失败：{exc}"}],
                    "isError": True,
                },
            )
        return
    failure(request_id, -32601, f"不支持的方法：{method}")


def main() -> int:
    for raw_line in sys.stdin.buffer:
        try:
            request = json.loads(raw_line)
            if not isinstance(request, dict):
                raise ValueError("请求必须是 JSON 对象")
            handle_request(request)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            failure(None, -32700, f"无效 JSON：{exc}")
        except Exception as exc:  # Keep the MCP process alive after an unexpected request error.
            print(f"{SERVER_NAME}: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            failure(None, -32603, "MCP 服务内部错误")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
