"""Channel D: Directory pool monitor (master_directory_pool.csv + curated accessible AI directories)."""

from __future__ import annotations

import csv
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
from typing import Any
from urllib import request
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "directory_pool"
CHANNEL_NAME = "D-外链目录池新站"

DEFAULT_DIRECTORY_POOL_CSV = Path("/opt/data/home/.orca/bots/bot/data/master_directory_pool.csv")

# Curated high-signal directories with recent/new product listings (verified accessible or graceful warn)
CURATED_DIRECTORY_TARGETS: list[dict[str, Any]] = [
    {
        "name": "BetaList",
        "domain": "betalist.com",
        "url": "https://betalist.com/",
        "href_pattern": r"^/startups/[a-z0-9-]+/?$",
        "site_type": "tool",
    },
    {
        "name": "FutureTools",
        "domain": "futuretools.io",
        "url": "https://www.futuretools.io/",
        "href_pattern": r"^/tools/[a-z0-9-]+/?$",
        "site_type": "tool",
    },
    {
        "name": "Dang.ai",
        "domain": "dang.ai",
        "url": "https://dang.ai/",
        "href_pattern": r"^/tool/[a-z0-9-]+/?$",
        "site_type": "tool",
    },
    {
        "name": "AIPure",
        "domain": "aipure.ai",
        "url": "https://aipure.ai/",
        "href_pattern": r"^/products/[a-z0-9-]+/?$",
        "site_type": "tool",
    },
    {
        "name": "ToolPilot",
        "domain": "toolpilot.ai",
        "url": "https://www.toolpilot.ai/",
        "href_pattern": r"^/products/[a-z0-9-]+/?$",
        "site_type": "tool",
    },
    {
        "name": "SaaS AI Tools",
        "domain": "saasaitools.com",
        "url": "https://saasaitools.com/",
        "href_pattern": r"^/tool/[a-z0-9-]+/?$",
        "site_type": "tool",
    },
]

_DIR_NOISE = frozenset({
    "submit", "login", "signup", "sign in", "register", "pricing", "about",
    "contact", "privacy", "terms", "blog", "categories", "all tools", "more",
    "featured", "trending", "popular", "new", "home", "advertise",
})


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            href = (dict(attrs).get("href") or "").strip()
            if href:
                self._href = href
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            text = " ".join("".join(self._buf).split()).strip()
            self.links.append((self._href, text))
            self._href = None
            self._buf = []


def load_directory_pool_index(csv_path: Path) -> dict[str, dict[str, Any]]:
    """Load master_directory_pool.csv keyed by lowercase domain."""
    index: dict[str, dict[str, Any]] = {}
    if not csv_path.exists():
        return index
    try:
        with csv_path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                dom = str(row.get("domain") or "").strip().lower()
                if dom:
                    index[dom] = dict(row)
    except Exception:
        return {}
    return index


def parse_directory_html(
    html_text: str,
    target: dict[str, Any],
    *,
    limit_per_dir: int = 12,
) -> list[ChannelSignal]:
    """Extract recently listed tool/startup names from a directory HTML page."""
    parser = _AnchorParser()
    try:
        parser.feed(html_text)
    except Exception:
        return []

    pat = re.compile(str(target.get("href_pattern") or r"^/(?:tool|tools|product|products|startups)/[a-z0-9-]+"), re.I)
    base_url = str(target["url"]).rstrip("/")
    dir_name = str(target["name"])
    signals: list[ChannelSignal] = []
    seen: set[str] = set()

    for href, txt in parser.links:
        path = urlsplit(href).path if href.startswith("http") else href
        if not pat.search(path):
            continue
        clean_txt = " ".join(unescape(txt).split()).strip(" ·-|:")
        if not clean_txt or len(clean_txt) < 3 or len(clean_txt.split()) > 6:
            slug = path.rstrip("/").split("/")[-1]
            clean_txt = " ".join(w.capitalize() for w in slug.split("-") if w)
        low = clean_txt.lower()
        if not clean_txt or low in _DIR_NOISE or low in seen or len(clean_txt) < 3:
            continue
        seen.add(low)
        full_url = href if href.startswith("http") else f"{base_url}{href if href.startswith('/') else '/' + href}"
        signals.append(ChannelSignal(
            keyword=clean_txt[:45],
            generic_term="",
            channel=CHANNEL_ID,
            source="directory_pool",
            source_url=full_url,
            evidence_text=f"目录 {dir_name} 新上架/首页推荐: {clean_txt}",
            heat_score=68,
            heat_label=f"目录巡检 ({dir_name})",
            site_type_hint=target.get("site_type") or "tool",
            raw_meta={"sub_channel": f"D-目录池({dir_name})", "directory": dir_name},
        ))
        if len(signals) >= limit_per_dir:
            break
    return signals


def run_directory_pool(ctx: ChannelContext) -> ChannelResult:
    """Run Channel D: inspect curated accessible directories from master_directory_pool.csv."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    pool_csv = Path(ctx.options.get("directory_pool_csv") or DEFAULT_DIRECTORY_POOL_CSV)
    pool_index = load_directory_pool_index(pool_csv)

    targets = list(ctx.options.get("directory_targets") or CURATED_DIRECTORY_TARGETS)
    limit_per_dir = int(ctx.options.get("directory_limit_per_site") or 10)
    ua = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )

    signals: list[ChannelSignal] = []
    seen_kw: set[str] = set()
    for tgt in targets:
        url = str(tgt["url"])
        try:
            req = request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*"})
            with request.urlopen(req, timeout=min(ctx.config.http_timeout, 10)) as resp:
                status = int(getattr(resp, "status", 200))
                html = resp.read().decode("utf-8", errors="ignore")
        except HTTPError as exc:
            warnings.append(f"{tgt['name']} ({url}): HTTP {exc.code}")
            exc.close()
            continue
        except Exception as exc:
            warnings.append(f"{tgt['name']} ({url}): {type(exc).__name__}: {str(exc)[:80]}")
            continue

        if status != 200 or not html:
            warnings.append(f"{tgt['name']} ({url}): HTTP {status}")
            continue

        for sig in parse_directory_html(html, tgt, limit_per_dir=limit_per_dir):
            norm = sig.keyword.lower()
            if norm not in seen_kw:
                seen_kw.add(norm)
                if tgt.get("domain") in pool_index:
                    sig.raw_meta["pool_source_count"] = pool_index[tgt["domain"]].get("source_count", "")
                signals.append(sig)

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
        meta={"pool_total_rows": len(pool_index), "targets_checked": len(targets)},
    )
