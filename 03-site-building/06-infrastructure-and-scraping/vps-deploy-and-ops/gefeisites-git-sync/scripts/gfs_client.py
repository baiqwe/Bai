#!/usr/bin/env python3
"""GeFeiSites MCP client & Markdown frontmatter helpers (stdlib only).

Reads GFS_MCP_TOKEN (required) and GFS_MCP_URL (optional) from environment
variables or a local .env file at the repository root. Never hardcode tokens.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_MCP_URL = "https://engine.stepsnip.com/mcp"


def load_dotenv(env_path: pathlib.Path | None = None) -> None:
    path = env_path or (REPO_ROOT / ".env")
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


class GFSClient:
    def __init__(self) -> None:
        load_dotenv()
        self.url = os.environ.get("GFS_MCP_URL", DEFAULT_MCP_URL).strip()
        self.token = os.environ.get("GFS_MCP_TOKEN", "").strip()
        if not self.token:
            sys.exit(
                "错误：未找到环境变量 GFS_MCP_TOKEN。\n"
                "请先在终端设置 export GFS_MCP_TOKEN='你的令牌'，或在仓库根目录创建 .env 文件。"
            )
        self._req_id = 0

    def call(self, tool_name: str, arguments: dict[str, Any] | None = None) -> Any:
        self._req_id += 1
        payload = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": self._req_id,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments or {}},
            }
        )
        out = subprocess.check_output(
            [
                "curl",
                "-fsS",
                "-X",
                "POST",
                self.url,
                "-H",
                "Content-Type: application/json",
                "-H",
                "Accept: application/json, text/event-stream",
                "-H",
                f"Authorization: Bearer {self.token}",
                "-d",
                payload,
            ]
        )
        res = json.loads(out.decode("utf-8"))
        if "error" in res:
            raise RuntimeError(f"MCP error calling {tool_name}: {res['error']}")
        result = res.get("result", {})
        if result.get("isError"):
            text = (result.get("content") or [{}])[0].get("text", "")
            raise RuntimeError(f"Tool error calling {tool_name}: {text}")
        content = result.get("content") or []
        text = content[0].get("text", "") if content else ""
        try:
            return json.loads(text)
        except Exception:
            return text


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def page_path_to_relfile(page_path: str) -> pathlib.Path:
    """Map URL path ('/', '/about', '/blog/post-1') -> pages/*.md relative path."""
    if page_path == "/" or not page_path.strip("/"):
        return pathlib.Path("index.md")
    clean = page_path.strip("/")
    return pathlib.Path(f"{clean}.md")


def format_page_file(meta: dict[str, Any], body: str) -> str:
    """Serialize page metadata (JSON frontmatter block) + Markdown body into one .md file."""
    header = json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=False)
    clean_body = body or ""
    if clean_body and not clean_body.endswith("\n"):
        clean_body += "\n"
    return f"---\n{header}\n---\n{clean_body}"


def parse_page_file(raw: str) -> tuple[dict[str, Any], str]:
    """Parse a page .md file produced by format_page_file back into (meta, body)."""
    if not raw.startswith("---\n"):
        raise ValueError("Page file must start with '---\\n' JSON frontmatter block")
    end_idx = raw.find("\n---\n", 4)
    if end_idx == -1:
        if raw.rstrip().endswith("\n---"):
            end_idx = raw.rfind("\n---")
            meta_str = raw[4:end_idx]
            body = ""
        else:
            raise ValueError("Closing '\\n---\\n' frontmatter delimiter not found")
    else:
        meta_str = raw[4:end_idx]
        body = raw[end_idx + 5 :]
    meta = json.loads(meta_str)
    return meta, body.rstrip("\n")
