#!/usr/bin/env python3
"""Safely push local changes in sites/<domain>/ to GeFeiSites MCP.

Safety workflow (enforced automatically):
1. Compare current engine content against sites/<domain>/.sync_snapshot.json.
   If the engine has changes not yet pulled into this repo (e.g. edited directly
   by an SEO Agent), abort and ask to run pull_sites.py first (unless --force).
2. Push only modified theme files (theme_put), pages (page_upsert), online tools
   (site_tool_put), public data (data_put), and new SVG assets (asset_put).
3. Run preview + check and print preview URL & findings.
4. Never publish automatically unless --publish is explicitly passed.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

from gfs_client import (
    REPO_ROOT,
    GFSClient,
    parse_page_file,
    sha256_text,
)
from pull_sites import canonical_page_text, pull_one_site


def collect_remote_hashes(client: GFSClient, domain: str) -> dict[str, dict[str, str]]:
    detail = client.call("get_site", {"site": domain})
    remote: dict[str, dict[str, str]] = {"theme": {}, "pages": {}, "tools": {}, "data": {}}

    for tf in detail.get("theme", []):
        p = tf["path"]
        txt = client.call("theme_get", {"site": domain, "path": p})
        if not isinstance(txt, str):
            txt = json.dumps(txt, ensure_ascii=False, indent=2)
        remote["theme"][p] = sha256_text(txt)

    for pg in detail.get("pages", []):
        p = pg["path"]
        pdetail = client.call("page_get", {"site": domain, "path": p})
        remote["pages"][p] = sha256_text(canonical_page_text(pdetail))

    tools_res = client.call("site_tool_list", {"site": domain})
    tools_list = tools_res.get("tools", []) if isinstance(tools_res, dict) else (tools_res if isinstance(tools_res, list) else [])
    for tl in tools_list:
        key = tl["key"]
        td = client.call("site_tool_get", {"site": domain, "key": key})
        tmeta = {"key": td.get("key", key), "title": td.get("title", ""), "libs": td.get("libs") or []}
        remote["tools"][key] = sha256_text(
            json.dumps(
                {
                    "meta": tmeta,
                    "html": (td.get("html") or "").rstrip("\n"),
                    "css": (td.get("css") or "").rstrip("\n"),
                    "js": (td.get("js") or "").rstrip("\n"),
                },
                sort_keys=True,
            )
        )
    return remote


def main() -> None:
    parser = argparse.ArgumentParser(description="Push local site changes to GeFeiSites safely.")
    parser.add_argument("--site", required=True, help="Site domain, e.g. wingdingstranslator.org")
    parser.add_argument("--force", action="store_true", help="Proceed even if engine has unpulled remote edits")
    parser.add_argument("--publish", action="store_true", help="Publish after check passes (only after owner approval)")
    parser.add_argument("--note", default="", help="Publish version note when --publish is used")
    args = parser.parse_args()

    domain = args.site
    site_dir = REPO_ROOT / "sites" / domain
    if not site_dir.is_dir():
        sys.exit(f"错误：找不到目录 {site_dir}")

    snap_file = site_dir / ".sync_snapshot.json"
    if not snap_file.is_file():
        sys.exit(f"错误：缺少同步基线 {snap_file}，请先运行 python3 scripts/pull_sites.py --site {domain}")
    baseline = json.loads(snap_file.read_text(encoding="utf-8"))

    client = GFSClient()
    print(f"[1/4] 正在对比 {domain} 引擎当前内容，防止覆盖远端改动 ...")
    remote = collect_remote_hashes(client, domain)

    drifts: list[str] = []
    for section in ("theme", "pages", "tools"):
        base_sec = baseline.get(section, {})
        rem_sec = remote.get(section, {})
        for k, rhash in rem_sec.items():
            if k not in base_sec:
                drifts.append(f"引擎新增了仓库里没有的 {section}: {k}")
            elif base_sec[k] != rhash:
                drifts.append(f"引擎上的 {section} 已被外部修改: {k}")

    if drifts and not args.force:
        print("\n⚠️ 检测到引擎里有仓库尚未同步的新改动，已停止推送以防覆盖：")
        for item in drifts:
            print(f"  - {item}")
        sys.exit(f"\n请先运行：python3 scripts/pull_sites.py --site {domain} 把远端改动拉回仓库合并后再推。")

    pushed: list[str] = []

    # Push modified/new theme files
    theme_dir = site_dir / "theme"
    if theme_dir.is_dir():
        for f in sorted(theme_dir.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(theme_dir).as_posix()
            content = f.read_text(encoding="utf-8")
            if remote["theme"].get(rel) != sha256_text(content):
                client.call("theme_put", {"site": domain, "path": rel, "content": content})
                pushed.append(f"theme:{rel}")

    # Push modified/new online tools
    tools_dir = site_dir / "tools"
    if tools_dir.is_dir():
        for tdir in sorted(tools_dir.iterdir()):
            if not tdir.is_dir() or not (tdir / "tool.json").is_file():
                continue
            tmeta = json.loads((tdir / "tool.json").read_text(encoding="utf-8"))
            key = tmeta["key"]
            html = (tdir / "tool.html").read_text(encoding="utf-8").rstrip("\n") if (tdir / "tool.html").is_file() else ""
            css = (tdir / "tool.css").read_text(encoding="utf-8").rstrip("\n") if (tdir / "tool.css").is_file() else ""
            js = (tdir / "tool.js").read_text(encoding="utf-8").rstrip("\n") if (tdir / "tool.js").is_file() else ""
            cur_hash = sha256_text(json.dumps({"meta": tmeta, "html": html, "css": css, "js": js}, sort_keys=True))
            if remote["tools"].get(key) != cur_hash:
                client.call(
                    "site_tool_put",
                    {"site": domain, "key": key, "title": tmeta.get("title", key), "libs": tmeta.get("libs", []), "html": html, "css": css, "js": js},
                )
                pushed.append(f"tool:{key}")

    # Push modified/new pages
    pages_dir = site_dir / "pages"
    changed_page_paths: list[str] = []
    if pages_dir.is_dir():
        for f in sorted(pages_dir.rglob("*.md")):
            raw = f.read_text(encoding="utf-8")
            meta, body = parse_page_file(raw)
            ppath = meta["path"]
            # Compare canonical hash
            full_obj = dict(meta)
            full_obj["body"] = body
            if remote["pages"].get(ppath) != sha256_text(canonical_page_text(full_obj)):
                args_up: dict[str, Any] = {"site": domain, "body": body}
                args_up.update(meta)
                client.call("page_upsert", args_up)
                pushed.append(f"page:{ppath}")
                changed_page_paths.append(ppath)

    # Push new local SVG assets not yet in manifest
    assets_dir = site_dir / "assets"
    manifest_file = assets_dir / "manifest.json"
    known_files: set[str] = set()
    if manifest_file.is_file():
        for a in json.loads(manifest_file.read_text(encoding="utf-8")):
            if isinstance(a, dict) and a.get("url"):
                known_files.add(a["url"].split("/")[-1])
    if assets_dir.is_dir():
        for svg_file in sorted(assets_dir.glob("*.svg")):
            if svg_file.name not in known_files and "." not in svg_file.stem:
                res = client.call(
                    "asset_put",
                    {"site": domain, "name": svg_file.name, "svg": svg_file.read_text(encoding="utf-8"), "note": svg_file.stem},
                )
                pushed.append(f"asset:{svg_file.name}->{res.get('url')}")

    # Push modified public data items
    data_dir = site_dir / "data"
    if data_dir.is_dir():
        for col_dir in sorted(data_dir.iterdir()):
            if not col_dir.is_dir():
                continue
            col_name = col_dir.name
            for jf in sorted(col_dir.glob("*.json")):
                txt = jf.read_text(encoding="utf-8")
                obj = json.loads(txt)
                kname = obj.get("key") or jf.stem.replace("__", "/")
                if baseline.get("data", {}).get(f"{col_name}/{kname}") != sha256_text(txt):
                    val = obj.get("value", obj)
                    put_args: dict[str, Any] = {"site": domain, "collection": col_name, "key": kname, "value": val}
                    if obj.get("release_at"):
                        put_args["release_at"] = obj["release_at"]
                    client.call("data_put", put_args)
                    pushed.append(f"data:{col_name}/{kname}")

    print(f"[2/4] 已推送改动项 ({len(pushed)}): {pushed if pushed else '无本地改动'}")

    preview_target = changed_page_paths[0] if changed_page_paths else "/"
    prev = client.call("preview", {"site": domain, "path": preview_target})
    print(f"[3/4] 预览链接 ({preview_target}): {prev.get('url') if isinstance(prev, dict) else prev}")

    chk = client.call("check", {"site": domain})
    print(f"[4/4] 体检结果: ok={chk.get('ok')} errors={chk.get('errors')} warnings={chk.get('warnings')}")
    if chk.get("findings"):
        print(json.dumps(chk["findings"], ensure_ascii=False, indent=2))

    # Refresh baseline snapshot after pushing
    pull_one_site(client, domain)

    if args.publish:
        if chk.get("errors", 0) > 0:
            sys.exit("错误：体检存在 error，已拒绝自动 publish。")
        pub = client.call("publish", {"site": domain, "note": args.note})
        print("\n=== 已发布上线 ===")
        print(json.dumps(pub, ensure_ascii=False, indent=2))
    else:
        print("\n（未自动发布：请将预览链接发给站长确认，站长同意后再传 --publish 上线。）")


if __name__ == "__main__":
    main()
