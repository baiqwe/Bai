#!/usr/bin/env python3
"""Pull all (or one) GeFeiSites websites into sites/<domain>/ in standard layout.

Usage:
  GFS_MCP_TOKEN=... python3 scripts/pull_sites.py
  GFS_MCP_TOKEN=... python3 scripts/pull_sites.py --site wingdingstranslator.org
"""

from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
from typing import Any

from gfs_client import (
    REPO_ROOT,
    GFSClient,
    format_page_file,
    page_path_to_relfile,
    sha256_text,
)

PAGE_META_KEYS = [
    "path",
    "kind",
    "title",
    "description",
    "template",
    "tool",
    "game_id",
    "status",
    "noindex",
    "publish_at",
    "content",
]


def canonical_page_text(pdetail: dict[str, Any]) -> str:
    body = pdetail.get("body") or ""
    meta: dict[str, Any] = {}
    for k in PAGE_META_KEYS:
        if k in pdetail and pdetail[k] not in (None, ""):
            meta[k] = pdetail[k]
        elif k in ("path", "kind", "title", "description", "status", "noindex", "content"):
            if k in pdetail:
                meta[k] = pdetail[k]
    return format_page_file(meta, body)


def pull_one_site(client: GFSClient, domain: str) -> dict[str, Any]:
    site_dir = REPO_ROOT / "sites" / domain
    if site_dir.exists():
        # Clean managed subdirs so deleted remote pages/themes don't linger
        for sub in ("theme", "pages", "tools", "games", "data"):
            target = site_dir / sub
            if target.exists():
                shutil.rmtree(target)
    for sub in ("theme", "pages", "tools", "games", "data", "assets"):
        (site_dir / sub).mkdir(parents=True, exist_ok=True)

    detail = client.call("get_site", {"site": domain})
    redirects = client.call("redirect_list", {"site": domain})
    site_meta = {
        "site": detail.get("site", {}),
        "domain": detail.get("domain", {}),
        "redirects": redirects if isinstance(redirects, list) else [],
    }
    (site_dir / "site.json").write_text(
        json.dumps(site_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    snapshot: dict[str, dict[str, str]] = {
        "theme": {},
        "pages": {},
        "tools": {},
        "data": {},
    }

    # 1. Theme files
    for tf in detail.get("theme", []):
        tpath = tf["path"]
        tcontent = client.call("theme_get", {"site": domain, "path": tpath})
        if not isinstance(tcontent, str):
            tcontent = json.dumps(tcontent, ensure_ascii=False, indent=2)
        out = site_dir / "theme" / tpath
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(tcontent, encoding="utf-8")
        snapshot["theme"][tpath] = sha256_text(tcontent)

    # 2. Pages (one Markdown file per page: JSON frontmatter + Markdown body)
    for pg in detail.get("pages", []):
        ppath = pg["path"]
        pdetail = client.call("page_get", {"site": domain, "path": ppath})
        serialized = canonical_page_text(pdetail)
        rel = page_path_to_relfile(ppath)
        out = site_dir / "pages" / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(serialized, encoding="utf-8")
        snapshot["pages"][ppath] = sha256_text(serialized)

    # 3. Online tools
    tools_res = client.call("site_tool_list", {"site": domain})
    tools_list = tools_res.get("tools", []) if isinstance(tools_res, dict) else (tools_res if isinstance(tools_res, list) else [])
    for tl in tools_list:
        key = tl["key"]
        tdetail = client.call("site_tool_get", {"site": domain, "key": key})
        tdir = site_dir / "tools" / key
        tdir.mkdir(parents=True, exist_ok=True)
        html = (tdetail.get("html") or "").rstrip("\n")
        css = (tdetail.get("css") or "").rstrip("\n")
        js = (tdetail.get("js") or "").rstrip("\n")
        tmeta = {
            "key": tdetail.get("key", key),
            "title": tdetail.get("title", ""),
            "libs": tdetail.get("libs") or [],
        }
        meta_txt = json.dumps(tmeta, ensure_ascii=False, indent=2) + "\n"
        (tdir / "tool.json").write_text(meta_txt, encoding="utf-8")
        if html:
            (tdir / "tool.html").write_text(html + ("\n" if not html.endswith("\n") else ""), encoding="utf-8")
        if css:
            (tdir / "tool.css").write_text(css + ("\n" if not css.endswith("\n") else ""), encoding="utf-8")
        if js:
            (tdir / "tool.js").write_text(js + ("\n" if not js.endswith("\n") else ""), encoding="utf-8")
        snapshot["tools"][key] = sha256_text(json.dumps({"meta": tmeta, "html": html, "css": css, "js": js}, sort_keys=True))

    # 4. Games
    games_res = client.call("game_list", {"site": domain})
    games_list = games_res.get("games", []) if isinstance(games_res, dict) else (games_res if isinstance(games_res, list) else [])
    (site_dir / "games" / "games.json").write_text(
        json.dumps(games_list, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # 5. Public storage data (data_get)
    cols_res = client.call("data_get", {"site": domain})
    collections = cols_res.get("collections", []) if isinstance(cols_res, dict) else (cols_res if isinstance(cols_res, list) else [])
    (site_dir / "data" / "collections.json").write_text(
        json.dumps(collections, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    data_items_count = 0
    for col in collections:
        col_name = col["collection"] if isinstance(col, dict) else str(col)
        keys_res = client.call("data_get", {"site": domain, "collection": col_name})
        keys = keys_res.get("keys", []) if isinstance(keys_res, dict) else (keys_res if isinstance(keys_res, list) else [])
        col_dir = site_dir / "data" / col_name
        col_dir.mkdir(parents=True, exist_ok=True)
        for kitem in keys:
            kname = kitem["key"] if isinstance(kitem, dict) else str(kitem)
            val = client.call("data_get", {"site": domain, "collection": col_name, "key": kname})
            txt = json.dumps(val, ensure_ascii=False, indent=2) + "\n"
            safe_k = kname.replace("/", "__")
            (col_dir / f"{safe_k}.json").write_text(txt, encoding="utf-8")
            snapshot["data"][f"{col_name}/{kname}"] = sha256_text(txt)
            data_items_count += 1

    # 6. Assets manifest & download available live assets
    assets_res = client.call("asset_list", {"site": domain})
    assets_list = assets_res.get("assets", []) if isinstance(assets_res, dict) else (assets_res if isinstance(assets_res, list) else [])
    (site_dir / "assets" / "manifest.json").write_text(
        json.dumps(assets_list, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    urls_to_fetch: set[str] = set()
    for a in assets_list:
        if isinstance(a, dict) and a.get("url"):
            urls_to_fetch.add(a["url"])
    st = detail.get("site", {}).get("settings", {})
    if isinstance(st.get("icon"), dict):
        for v in st["icon"].values():
            if isinstance(v, str) and v.startswith("/_a/"):
                urls_to_fetch.add(v)
    if isinstance(st.get("share_image"), dict) and isinstance(st["share_image"].get("url"), str):
        if st["share_image"]["url"].startswith("/_a/"):
            urls_to_fetch.add(st["share_image"]["url"])

    domain_ready = bool(detail.get("domain", {}).get("ready"))
    base_asset_host = f"https://{domain}"
    if not domain_ready and urls_to_fetch:
        prev = client.call("preview", {"site": domain, "path": "/"})
        if isinstance(prev, dict) and prev.get("url"):
            base_asset_host = prev["url"].rstrip("/")
    downloaded = 0
    for rel_url in sorted(urls_to_fetch):
        fname = rel_url.split("/")[-1]
        dest = site_dir / "assets" / fname
        if dest.exists() and dest.stat().st_size > 0:
            downloaded += 1
            continue
        r = subprocess.run(
            ["curl", "-fsSL", "--max-time", "15", f"{base_asset_host}{rel_url}", "-o", str(dest)]
        )
        if r.returncode == 0 and dest.exists() and dest.stat().st_size > 0:
            downloaded += 1
        elif dest.exists():
            dest.unlink()

    (site_dir / ".sync_snapshot.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    return {
        "domain": domain,
        "name": detail["site"]["name"],
        "live_version": detail["site"]["live_version"],
        "domain_ready": detail.get("domain", {}).get("ready"),
        "themes": len(snapshot["theme"]),
        "pages": len(snapshot["pages"]),
        "tools": len(snapshot["tools"]),
        "games": len(games_list),
        "data_items": data_items_count,
        "assets_manifest": len(assets_list),
        "assets_files": downloaded,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull GeFeiSites websites into local repo.")
    parser.add_argument("--site", help="Pull only a single site domain (default: all sites)")
    args = parser.parse_args()

    client = GFSClient()
    if args.site:
        domains = [args.site]
    else:
        sites = client.call("list_sites", {})
        domains = [s["domain"] for s in sites]

    results = []
    for d in domains:
        print(f"[pull] Syncing {d} ...", flush=True)
        results.append(pull_one_site(client, d))

    print("\n=== Pull Summary ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
