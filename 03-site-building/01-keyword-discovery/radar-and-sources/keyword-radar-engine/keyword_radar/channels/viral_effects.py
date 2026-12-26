"""Channel B: Viral social video effects & trending memes (MakeViral.ai + KnowYourMeme)."""

from __future__ import annotations

from html import unescape
from html.parser import HTMLParser
import re
from urllib import request
from urllib.error import HTTPError

from ..collectors.open_sources import OpenSourceCollector
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "viral_effects"
CHANNEL_NAME = "B-病毒特效与热梗"

_MAKEVIRAL_URLS = ("https://makeviral.ai/", "https://makeviral.ai/templates")
_MAKEVIRAL_CHROME_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class _MakeViralLinkParser(HTMLParser):
    """Extract (href, text) for /templates/ and /tools/ links on MakeViral.ai."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            href = (dict(attrs).get("href") or "").strip()
            if "/templates/" in href or "/tools/" in href:
                self._href = href
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._href is not None and data:
            self._buf.append(data)
            self._buf.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            text = " ".join("".join(self._buf).split()).strip()
            self.links.append((self._href, text))
            self._href = None
            self._buf = []


def _parse_views_num(text: str) -> int:
    m = re.search(r"(\d+(?:\.\d+)?)\s*([KMB])\b", text, re.I)
    if not m:
        return 0
    val = float(m.group(1))
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[m.group(2).upper()]
    return int(val * mult)


def _clean_makeviral_title(raw_text: str, href: str) -> str:
    """Clean MakeViral card text, stripping rank numbers, view banners, and credit/photo suffixes."""
    txt = " ".join(unescape(raw_text or "").split()).strip()
    # Strip leading card prefixes like "Video 4M views on the trend's top post " or "Video " or "#6 " or "6 "
    txt = re.sub(
        r"^(?:Video\s+)?(?:\d+(?:\.\d+)?[KMB]\s+views(?:\s+on\s+the\s+trend['’]s\s+top\s+post)?\s+)+",
        "",
        txt,
        flags=re.I,
    )
    txt = re.sub(r"^Video\s+", "", txt, flags=re.I)
    txt = re.sub(r"^#?\d{1,2}\s*(?=[A-Z])", "", txt)
    # Strip trailing badges / credits / photo requirements / views (even if glued)
    txt = re.sub(r"\bTrending\s+now\b.*$", "", txt, flags=re.I)
    txt = re.sub(r"(?:From\s*)?\d+\s*credits\b.*$", "", txt, flags=re.I)
    txt = re.sub(r"\b\d+\s+photos?\b.*$", "", txt, flags=re.I)
    txt = re.sub(r"\b\d+(?:\.\d+)?[KMB]\s+views\b.*$", "", txt, flags=re.I)
    txt = re.sub(r"\s+", " ", txt).strip(" ·-|:")

    # Always prefer clean slug when title is empty, too long, or still contains UI noise
    slug_part = href.rstrip("/").split("/")[-1]
    slug_clean = re.sub(
        r"^(?:ai-)|(?:-(?:ai-video|video-generator|trend|generator|ai-trend|ai-dance|maker))$",
        "",
        slug_part,
        flags=re.I,
    )
    slug_title = " ".join(w.capitalize() for w in slug_clean.split("-") if w)

    if not txt or len(txt) < 3 or len(txt.split()) > 5 or re.search(r"\bcredits?\b", txt, re.I):
        return slug_title[:45] if slug_title else txt[:45]
    return txt[:45]


def parse_makeviral_html(html_text: str, page_url: str = "https://makeviral.ai/") -> list[ChannelSignal]:
    """Parse MakeViral homepage/templates HTML into clean ChannelSignals without duplicate card noise."""
    parser = _MakeViralLinkParser()
    try:
        parser.feed(html_text)
    except Exception:
        return []

    signals: list[ChannelSignal] = []
    seen_norms: set[str] = set()
    for href, txt in parser.links:
        if not txt or len(txt) < 3:
            continue
        title = _clean_makeviral_title(txt, href)
        if not title or len(title) < 3:
            continue
        norm = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
        if not norm or norm in seen_norms or norm in ("templates", "tools", "home", "trending"):
            continue
        seen_norms.add(norm)
        views = _parse_views_num(txt)
        full_url = href if href.startswith("http") else f"https://makeviral.ai{href}"
        heat = min(100, 68 + (25 if views >= 1_000_000 else 15 if views >= 200_000 else 5))
        if views >= 1_000_000:
            heat_label = f"MakeViral 热门 ({views / 1_000_000:.1f}M播放)"
        elif views >= 1_000:
            heat_label = f"MakeViral 热门 ({views // 1_000}K播放)"
        elif "trending" in txt.lower():
            heat_label = "MakeViral 热门趋势"
        else:
            heat_label = "MakeViral 模板"
        signals.append(ChannelSignal(
            keyword=title,
            generic_term="",
            channel=CHANNEL_ID,
            source="makeviral_trending",
            source_url=full_url,
            evidence_text=txt[:140],
            heat_score=heat,
            heat_label=heat_label,
            site_type_hint="tool",
            raw_meta={"sub_channel": "B-病毒特效(MakeViral)", "views": views, "page_url": page_url},
        ))
        if len(signals) >= 40:
            break
    return signals


def _fetch_html(url: str, timeout: int) -> tuple[int, str]:
    req = request.Request(url, headers={"User-Agent": _MAKEVIRAL_CHROME_UA, "Accept": "text/html,*/*"})
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            return int(getattr(resp, "status", 200)), resp.read().decode("utf-8", errors="ignore")
    except HTTPError as exc:
        code = int(exc.code)
        exc.close()
        return code, ""


def run_viral_effects(ctx: ChannelContext) -> ChannelResult:
    """Run Channel B: MakeViral.ai + KnowYourMeme (via Google News RSS primary)."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    signals: list[ChannelSignal] = []
    seen_keys: set[str] = set()
    timeout = ctx.config.http_timeout

    # 1. MakeViral.ai
    for url in _MAKEVIRAL_URLS:
        try:
            status, html = _fetch_html(url, timeout=timeout)
            if status != 200 or not html:
                warnings.append(f"MakeViral {url}: HTTP {status}")
                continue
            for sig in parse_makeviral_html(html, page_url=url):
                key = sig.keyword.lower()
                if key not in seen_keys:
                    seen_keys.add(key)
                    signals.append(sig)
        except Exception as exc:
            warnings.append(f"MakeViral {url}: {type(exc).__name__}: {str(exc)[:100]}")

    # 2. KnowYourMeme via Google News RSS (bypasses direct 403)
    try:
        oc = OpenSourceCollector(timeout=timeout, user_agent=ctx.config.user_agent)
        for raw in oc.collect_knowyourmeme_trending(limit=15):
            key = raw.keyword.lower()
            if key in seen_keys:
                continue
            seen_keys.add(key)
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source="knowyourmeme_trending",
                source_url=raw.source_url,
                evidence_text=str((raw.raw_meta or {}).get("full_title") or raw.keyword),
                heat_score=68,
                heat_label="KnowYourMeme Trending (RSS)",
                site_type_hint="game",
                discovered_at=raw.discovered_at,
                raw_meta={**dict(raw.raw_meta), "sub_channel": "B-病毒热梗(KnowYourMeme)"},
            ))
    except Exception as exc:
        warnings.append(f"KnowYourMeme RSS: {type(exc).__name__}: {str(exc)[:100]}")

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
    )
