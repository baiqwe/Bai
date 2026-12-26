"""Channel F: New Site Radar (newsiteradar.app) with strict robots.txt, /api/ ban, 429 backoff, and site-data validation."""

from __future__ import annotations

from html import unescape
import json
import re
import time
from typing import Any
from urllib import request, robotparser
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "new_site_radar"
CHANNEL_NAME = "F-New Site Radar 新站雷达"

_BASE_URL = "https://newsiteradar.app"
_ROBOTS_URL = f"{_BASE_URL}/robots.txt"
_SITE_DATA_RE = re.compile(r'<script[^>]*\bid=["\']site-data["\'][^>]*>(.*?)</script>', re.S | re.I)
_DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9-]{2,})+$", re.I)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_RELEVANT_CATEGORIES = frozenset({
    "ai_tool", "saas", "devtool", "utility_tool", "gaming_entertainment",
})


def check_robots_allowed(url: str, *, user_agent: str = "KeywordRadar/1.0", timeout: int = 10) -> tuple[bool, str]:
    """Verify URL is not /api/ and is allowed by newsiteradar.app robots.txt."""
    path = urlsplit(url).path or "/"
    if "/api/" in path.lower() or path.lower().startswith("/api"):
        return False, f"Blocked forbidden /api/ path: {path}"
    rp = robotparser.RobotFileParser()
    try:
        req = request.Request(_ROBOTS_URL, headers={"User-Agent": user_agent})
        with request.urlopen(req, timeout=timeout) as resp:
            lines = resp.read().decode("utf-8", errors="ignore").splitlines()
        rp.parse(lines)
        allowed = rp.can_fetch(user_agent, url)
        return allowed, "" if allowed else f"Disallowed by robots.txt: {url}"
    except Exception as exc:
        # Fail-closed on robots.txt check? Wait: if robots.txt unreachable, warn & allow public /en/ only if not /api/
        return False, f"robots.txt check failed: {type(exc).__name__}: {str(exc)[:80]}"


def validate_site_data_records(raw_json: str) -> tuple[list[dict[str, Any]], int]:
    """Strictly validate <script id='site-data'> JSON array to prevent HTML/script pollution."""
    try:
        payload = json.loads(raw_json)
    except ValueError:
        return [], 1
    if not isinstance(payload, list):
        return [], 1

    valid: list[dict[str, Any]] = []
    rejected = 0
    for item in payload:
        if not isinstance(item, dict):
            rejected += 1
            continue
        domain = str(item.get("domain") or "").strip().lower()
        title = " ".join(unescape(str(item.get("title") or "")).split()).strip()
        list_date = str(item.get("list_date") or "").strip()[:10]
        if not domain or not _DOMAIN_RE.match(domain):
            rejected += 1
            continue
        if not title or len(title) < 3 or "<script" in title.lower():
            rejected += 1
            continue
        if list_date and not _DATE_RE.match(list_date):
            rejected += 1
            continue
        try:
            qscore = float(item.get("quality_score") or 0.0)
        except (TypeError, ValueError):
            qscore = 0.0
        valid.append({
            "domain": domain,
            "list_date": list_date,
            "final_url": str(item.get("final_url") or f"https://{domain}/").strip(),
            "title": title[:140],
            "category": str(item.get("category") or "").strip().lower(),
            "audience": str(item.get("audience") or "").strip().lower(),
            "monetization": str(item.get("monetization") or "").strip().lower(),
            "quality_score": qscore,
        })
    return valid, rejected


def _extract_keyword_from_site(rec: dict[str, Any]) -> str:
    """Derive clean search/product keyword from New Site Radar title/domain."""
    title = rec["title"]
    # Split on common separator (—, -, |, :, ·) and take concise product/tool phrase
    parts = [p.strip() for p in re.split(r"\s+[—–\-|·]\s+|:\s+", title) if p.strip()]
    candidate = parts[0] if parts else title
    # If first segment is just a brand (1 word) and second segment describes the tool, prefer second if concise
    if len(parts) >= 2 and len(parts[0].split()) <= 2 and 2 <= len(parts[1].split()) <= 6:
        candidate = parts[1]
    candidate = re.sub(r"^(?:free|online|best)\s+", "", candidate, flags=re.I).strip(" .!?")
    if len(candidate.split()) > 6:
        candidate = " ".join(candidate.split()[:5])
    if len(candidate) < 3:
        candidate = rec["domain"].split(".")[0].replace("-", " ")
    return candidate


def run_new_site_radar(ctx: ChannelContext) -> ChannelResult:
    """Run Channel F: scrape New Site Radar public HTML pages with strict compliance."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    signals: list[ChannelSignal] = []
    max_pages = max(1, int(ctx.options.get("new_site_radar_pages") or 2))
    delay_s = float(ctx.options.get("new_site_radar_delay") or 1.2)
    min_qscore = float(ctx.options.get("new_site_radar_min_quality") or 1.4)
    ua = ctx.config.user_agent

    # Verify robots.txt first
    first_url = f"{_BASE_URL}/en/?page=1"
    allowed, reason = check_robots_allowed(first_url, user_agent=ua, timeout=min(ctx.config.http_timeout, 10))
    if not allowed:
        return ChannelResult(
            channel_id=CHANNEL_ID,
            channel_name=CHANNEL_NAME,
            status="warn",
            warnings=[reason],
        )

    seen_domains: set[str] = set()
    total_rejected = 0
    rate_limited = False

    for page in range(1, max_pages + 1):
        if page > 1 and delay_s > 0:
            time.sleep(delay_s)
        page_url = f"{_BASE_URL}/en/?page={page}"
        if "/api/" in page_url:
            warnings.append(f"Skipped forbidden /api/ URL: {page_url}")
            continue
        try:
            req = request.Request(
                page_url,
                headers={"User-Agent": ua, "Accept": "text/html,application/xhtml+xml"},
            )
            with request.urlopen(req, timeout=ctx.config.http_timeout) as resp:
                status = int(getattr(resp, "status", 200))
                html = resp.read().decode("utf-8", errors="ignore")
        except HTTPError as exc:
            code = int(exc.code)
            exc.close()
            if code == 429:
                warnings.append(f"New Site Radar HTTP 429 rate-limited at page {page}; graceful stop")
                rate_limited = True
                break
            warnings.append(f"New Site Radar page {page}: HTTP {code}")
            break
        except Exception as exc:
            warnings.append(f"New Site Radar page {page}: {type(exc).__name__}: {str(exc)[:80]}")
            break

        if status == 429:
            warnings.append(f"New Site Radar HTTP 429 rate-limited at page {page}; graceful stop")
            rate_limited = True
            break
        if status != 200 or not html:
            warnings.append(f"New Site Radar page {page}: HTTP {status}")
            break

        m = _SITE_DATA_RE.search(html)
        if not m:
            warnings.append(f"New Site Radar page {page}: missing <script id='site-data'>")
            continue

        records, rejected = validate_site_data_records(m.group(1))
        total_rejected += rejected
        for rec in records:
            dom = rec["domain"]
            if dom in seen_domains:
                continue
            seen_domains.add(dom)
            cat = rec["category"]
            if cat and cat not in _RELEVANT_CATEGORIES:
                continue
            if rec["quality_score"] < min_qscore:
                continue

            kw = _extract_keyword_from_site(rec)
            st_hint = "game" if cat == "gaming_entertainment" else "tool"
            heat = min(90, int(60 + rec["quality_score"] * 10))
            signals.append(ChannelSignal(
                keyword=kw,
                generic_term="",
                channel=CHANNEL_ID,
                source="new_site_radar",
                source_url=page_url,
                evidence_text=f"{dom} ({rec['list_date']}, {cat}, Q={rec['quality_score']:.2f}): {rec['title']}",
                heat_score=heat,
                heat_label=f"NewSiteRadar Q={rec['quality_score']:.2f} ({rec['list_date']})",
                site_type_hint=st_hint,
                raw_meta={
                    "sub_channel": "F-NewSiteRadar",
                    "domain": dom,
                    "registered": rec["list_date"],
                    "category": cat,
                    "audience": rec["audience"],
                    "monetization": rec["monetization"],
                    "quality_score": rec["quality_score"],
                    "final_url": rec["final_url"],
                },
            ))

    status = "partial" if (rate_limited and signals) else ("ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok")))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
        meta={"pages_fetched": max_pages, "rejected_records": total_rejected},
    )
