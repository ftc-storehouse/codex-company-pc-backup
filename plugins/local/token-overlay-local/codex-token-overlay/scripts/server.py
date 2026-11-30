"""Serve the installed Windows Overlay's read-only probe through MCP."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


VERSION = "0.1.0"
TOOL = "show_token_usage"
REFRESH_TOOL = "refresh_token_usage"
VIEW = "ui://codex-token-overlay/token-usage"
MIME = "text/html;profile=mcp-app"
PROTOCOLS = {"2025-03-26", "2025-06-18", "2025-11-25"}
THREAD_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I | re.ASCII)
COUNTERS = {
    "total_tokens": "TotalTokens",
    "input_tokens": "InputTokens",
    "cached_input_tokens": "CachedInputTokens",
    "uncached_input_tokens": "UncachedInputTokens",
    "output_tokens": "OutputTokens",
    "reasoning_output_tokens": "ReasoningOutputTokens",
}
PARAMETERS = {
    "type": "object",
    "properties": {"thread_id": {"type": "string", "description": "完整的 Codex 聊天 UUID"}},
    "required": ["thread_id"],
    "additionalProperties": False,
}
ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
TOOLS = [
    {
        "name": TOOL,
        "title": "打开 Token 用量",
        "description": (
            "在 Codex 打开指定聊天的 Token 用量面板，并返回细分计数。"
            "查看当前聊天时，使用已知的聊天 UUID。"
            "需要读取本地环境时，可在当前聊天通过 PowerShell 查询 `$env:CODEX_SESSION_ID`"
            " 或 `$env:CODEX_THREAD_ID`。不要使用最后更新的其他聊天。"
        ),
        "inputSchema": PARAMETERS,
        "annotations": ANNOTATIONS,
        "_meta": {"ui": {"resourceUri": VIEW, "visibility": ["model"]}},
    },
    {
        "name": REFRESH_TOOL,
        "description": "刷新面板已绑定的聊天 UUID 的 Token 用量。",
        "inputSchema": PARAMETERS,
        "annotations": ANNOTATIONS,
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]
RESOURCE = {"uri": VIEW, "name": "Token 用量", "mimeType": MIME}


def read_usage(thread_id):
    if not isinstance(thread_id, str) or not THREAD_ID.fullmatch(thread_id):
        raise ValueError("请提供完整的 Codex 聊天 UUID。")
    thread_id = thread_id.lower()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if os.name != "nt" or not local_app_data:
        raise ValueError("这个插件需要 Windows 版 Codex Token Overlay。")
    executable = Path(local_app_data) / "Programs" / "CodexTokenOverlay" / "CodexTokenOverlay.exe"
    if not executable.is_file():
        raise ValueError("找不到本机安装的 Codex Token Overlay。")

    with TemporaryDirectory(prefix="codex-overlay-") as directory:
        output = Path(directory) / "usage.json"
        try:
            subprocess.run(
                [str(executable), "--probe", str(output), thread_id],
                check=True,
                timeout=7,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            snapshot = json.loads(output.read_text(encoding="utf-8-sig"))
        except (OSError, subprocess.SubprocessError, ValueError):
            raise ValueError("无法读取本地 Token 用量，请稍后刷新。") from None

    if snapshot is None:
        return {"thread_id": thread_id, "status": "waiting"}
    if snapshot["ThreadId"].lower() != thread_id:
        raise ValueError("返回的用量与指定聊天不匹配。")
    return {
        "thread_id": thread_id,
        "status": "ready",
        **{name: snapshot[field] for name, field in COUNTERS.items()},
        "cache_hit_percent": snapshot["CacheHitPercent"],
        "context_used_tokens": snapshot["ContextUsedTokens"] if snapshot["HasContextUsage"] else None,
        "context_window_tokens": snapshot["ContextWindowTokens"] if snapshot["HasContextUsage"] else None,
        "updated_at": snapshot["UpdatedAtUtc"],
    }


def tool_result(arguments):
    try:
        usage = read_usage(arguments.get("thread_id"))
    except ValueError as error:
        return {"isError": True, "content": [{"type": "text", "text": str(error)}]}

    message = "这个聊天暂时没有本地 Token 记录。"
    if usage["status"] == "ready":
        labels = ["累计", "输入", "缓存输入", "未缓存输入", "输出", "推理输出"]
        lines = [f"{label} {usage[key]:,}" for label, key in zip(labels, COUNTERS)]
        lines.append(f"缓存命中率 {usage['cache_hit_percent']:.1f}%")
        if usage["context_used_tokens"] is not None:
            lines.append(f"上下文 {usage['context_used_tokens']:,} / {usage['context_window_tokens']:,}")
        message = "\n".join(lines)
    return {"content": [{"type": "text", "text": message}], "structuredContent": usage}


def handle(request):
    method = request.get("method")
    params = request.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        return {
            "protocolVersion": requested if requested in PROTOCOLS else "2025-11-25",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "codex-token-overlay", "version": VERSION},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call" and params.get("name") in {TOOL, REFRESH_TOOL}:
        return tool_result(params.get("arguments") or {})
    if method == "resources/list":
        return {"resources": [RESOURCE]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read" and params.get("uri") == VIEW:
        html = Path(__file__).with_name("token-usage.html").read_text(encoding="utf-8")
        return {"contents": [{**RESOURCE, "text": html}]}
    return None


def main():
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except ValueError:
            continue
        if not isinstance(request, dict) or "id" not in request:
            continue
        response = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            result = handle(request)
            if result is None:
                response["error"] = {"code": -32601, "message": "Method or resource not found"}
            else:
                response["result"] = result
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            response["error"] = {"code": -32603, "message": "Unable to process the request"}
        print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
