"""Blog-comment backlink pool incremental crawler (Bot scraper capability).

Crawls a configured pool of active blog comment pages (e.g., config/backlink_sources.json),
extracts outbound commenter domains, diffs against SQLite baseline to surface newly emerging
indie sites, probes homepage title/H1 + RDAP registration date, and emits RawSignals.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html import unescape
from html.parser import HTMLParser
from http.client import HTTPException
import json
from pathlib import Path
import re
from typing import Any
from urllib import request
from urllib.parse import urlsplit

from ..models import RawSignal
from .pubspy_watcher import PubSpyWatcher
from .rdap_client import RdapClient, registrable_domain

_EXCLUDED_OUTBOUND_DOMAINS: frozenset[str] = frozenset({
    "wordpress.org", "wordpress.com", "gravatar.com", "akismet.com", "automattic.com",
    "google.com", "googleapis.com", "googleusercontent.com", "gstatic.com", "youtube.com", "youtu.be",
    "facebook.com", "fb.com", "instagram.com", "twitter.com", "x.com", "t.co", "linkedin.com",
    "pinterest.com", "reddit.com", "tiktok.com", "discord.com", "discord.gg", "telegram.org", "t.me",
    "wikipedia.org", "wikimedia.org", "w3.org", "schema.org", "creativecommons.org",
    "apple.com", "microsoft.com", "amazon.com", "amzn.to", "github.com", "gitlab.com",
    "cloudflare.com", "mozilla.org", "vimeo.com", "medium.com", "substack.com",
    "tumblr.com", "blogger.com", "blogspot.com", "disqus.com", "feedburner.com",
    "bit.ly", "tinyurl.com", "goo.gl", "ow.ly", "addtoany.com", "sharethis.com",
    "nytimes.com", "theguardian.com", "bbc.co.uk", "bbc.com", "cnn.com", "forbes.com",
    "shopify.com", "wix.com", "squarespace.com", "webflow.com", "godaddy.com", "namecheap.com",
    "mailchimp.com", "paypal.com", "stripe.com", "patreon.com", "ko-fi.com",
})


class _AnchorExtractor(HTMLParser):
    """Extract (href, anchor_text) pairs from HTML without external dependencies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            attr_map = dict(attrs)
            href = (attr_map.get("href") or "").strip()
            if href.startswith(("http://", "https://")):
                self._href = href
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            text = " ".join("".join(self._buf).split()).strip()
            self.links.append((self._href, text[:120]))
            self._href = None
            self._buf = []


def extract_outbound_links(html_text: str, page_url: str) -> list[dict[str, str]]:
    """Extract unique external HTTP(S) domains linked from a blog page."""
    host_root = registrable_domain(page_url)
    parser = _AnchorExtractor()
    try:
        parser.feed(html_text)
    except Exception:
        return []

    found: dict[str, dict[str, str]] = {}
    for href, anchor in parser.links:
        dom = registrable_domain(href)
        if not dom or dom == host_root or dom in _EXCLUDED_OUTBOUND_DOMAINS:
            continue
        # Skip obvious image/media/asset file links
        path_lower = urlsplit(href).path.lower()
        if path_lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".pdf", ".css", ".js", ".xml")):
            continue
        if dom not in found:
            found[dom] = {"domain": dom, "url": href, "anchor": anchor, "source_url": page_url}
    return list(found.values())


class BacklinkCommentRadar:
    """Concurrent blog-comment backlink pool crawler with baseline diffing."""

    def __init__(
        self,
        timeout: int = 10,
        max_workers: int = 8,
        user_agent: str = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    ) -> None:
        self.timeout = timeout
        self.max_workers = max(1, int(max_workers))
        self.user_agent = user_agent

    @staticmethod
    def load_source_urls(path: str | Path) -> list[str]:
        p = Path(path)
        if not p.exists():
            return []
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            urls = data.get("comment_pages") or data.get("urls") or []
        elif isinstance(data, list):
            urls = data
        else:
            urls = []
        return list(dict.fromkeys(u.strip() for u in urls if isinstance(u, str) and u.strip().startswith("http")))

    def _fetch_page(self, url: str) -> tuple[str, list[dict[str, str]], str]:
        req = request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read(512_000)
                html_text = raw.decode("utf-8", errors="replace")
            return url, extract_outbound_links(html_text, url), ""
        except (OSError, HTTPException, ValueError) as exc:
            return url, [], str(exc) or type(exc).__name__

    def scan(
        self,
        source_urls: list[str],
        db: Any | None = None,
        max_pages: int = 30,
        probe_top: int = 15,
        limit: int = 40,
        max_domain_age_days: int = 180,
    ) -> dict[str, Any]:
        """Crawl comment pages, diff against SQLite baseline, probe new sites, and return RawSignals."""
        pages = source_urls[: max(1, max_pages)] if source_urls else []
        if not pages:
            return {"pages_scanned": 0, "pages_ok": 0, "domains_found": 0, "new_domains": 0, "signals": []}

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            page_results = list(pool.map(self._fetch_page, pages))

        pages_ok = sum(1 for _, _, err in page_results if not err)
        by_domain: dict[str, dict[str, Any]] = {}
        for page_url, links, err in page_results:
            if err:
                continue
            for lk in links:
                dom = lk["domain"]
                entry = by_domain.setdefault(
                    dom,
                    {"domain": dom, "url": lk["url"], "pages": set(), "anchors": []},
                )
                entry["pages"].add(page_url)
                if lk["anchor"] and lk["anchor"] not in entry["anchors"]:
                    entry["anchors"].append(lk["anchor"])

        # Diff against SQLite baseline (if db provided)
        existing_domains: set[str] = set()
        if db is not None and hasattr(db, "get_seen_backlink_domains"):
            existing_domains = db.get_seen_backlink_domains()

        ranked = sorted(
            by_domain.values(),
            key=lambda e: (e["domain"] in existing_domains, -len(e["pages"]), e["domain"]),
        )

        # Probe homepage title & RDAP age for top candidates
        prober = PubSpyWatcher(timeout=min(self.timeout, 8))
        rdap = RdapClient(timeout=min(self.timeout, 6))
        discovered_at = datetime.now(UTC).isoformat()

        signals: list[RawSignal] = []
        new_count = 0
        for idx, entry in enumerate(ranked[: max(limit, probe_top)]):
            dom = entry["domain"]
            is_new = dom not in existing_domains
            if is_new:
                new_count += 1

            title = ""
            h1 = ""
            reg_date = ""
            age_days: int | None = None
            if idx < probe_top:
                meta = prober.probe_homepage(dom)
                title = unescape(str(meta.get("title") or "")).strip()
                h1 = unescape(str(meta.get("h1") or "")).strip()
                rdap_res = rdap.lookup_domain_age(dom)
                reg_date = rdap_res.get("registration_date") or ""
                age_days = rdap_res.get("domain_age_days")

            # Skip very old unrelated blog/reference sites if RDAP confirms age > max_domain_age_days
            if age_days is not None and max_domain_age_days > 0 and age_days > max_domain_age_days:
                continue

            kw = PubSpyWatcher.domain_to_keyword(dom, title, h1)
            if not kw or len(kw) < 3:
                continue
            st_hint = PubSpyWatcher.infer_site_type(dom, title, h1)
            signals.append(RawSignal(
                keyword=kw,
                source="backlink_comment_radar",
                site_type_hint=st_hint,
                source_url=entry["url"],
                discovered_at=discovered_at,
                raw_meta={
                    "domain": dom,
                    "status": "纯新冒头" if is_new else "持续铺链",
                    "hit_pages": len(entry["pages"]),
                    "sample_source": next(iter(entry["pages"]), ""),
                    "anchors": entry["anchors"][:3],
                    "title": title,
                    "registered": reg_date,
                    "domain_age_days": age_days,
                },
            ))
            if len(signals) >= limit:
                break

        if db is not None and hasattr(db, "record_backlink_domains"):
            db.record_backlink_domains(list(by_domain.keys()))

        return {
            "pages_scanned": len(pages),
            "pages_ok": pages_ok,
            "domains_found": len(by_domain),
            "new_domains": new_count,
            "signals": signals,
        }
