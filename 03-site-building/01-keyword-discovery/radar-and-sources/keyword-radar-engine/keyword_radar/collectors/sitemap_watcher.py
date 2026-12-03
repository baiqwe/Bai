"""Discover candidate keywords from competitor sitemaps."""

from collections import deque
from datetime import UTC, datetime
import gzip
import re
from typing import Any
from urllib import request
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree
import zlib

from ..db import RadarDB
from ..models import RawSignal, VALID_SITE_TYPES

_CONTENT_HINTS = ("tool", "game", "wiki", "guide", "converter", "ai", "post")
_NOISY_SITEMAPS = (
    "/author", "/tag", "/category", "-zh", "-ja", "-ko", "-pt", "-es", "-de", "-fr", "archive-201",
)
_NOISY_SEGMENTS = {
    "author", "tag", "tags", "category", "categories", "page", "feed",
    "wp-content", "wp-json", "chess-videos", "devlog",
}
_LANGUAGE_ROOTS = {"zh", "tw", "ko", "ja", "pt", "es", "de", "fr", "en", "ru", "ar"}
_NAV_SLUGS = {
    "contact", "about", "privacy", "privacy-policy", "terms", "terms-of-service",
    "login", "signup", "faq", "subscription-faq", "financial-literacy",
    "contact-us-about-subscriptions", "sitemap",
    "game", "games", "tool", "tools", "wiki", "guide", "guides", "index",
}


class SitemapWatcher:
    def __init__(self, timeout: int = 15, user_agent: str = "KeywordRadar/1.0"):
        self.timeout = timeout
        self.user_agent = user_agent

    def fetch_sitemap_urls(self, sitemap_url: str, max_urls: int = 500) -> list[str]:
        pending = deque([sitemap_url])
        visited = {sitemap_url}
        urls = {}
        while pending and len(urls) < max_urls:
            current = pending.popleft()
            try:
                req = request.Request(current, headers={"User-Agent": self.user_agent})
                with request.urlopen(req, timeout=self.timeout) as response:
                    data = response.read()
                if data.startswith(b"\x1f\x8b"):
                    data = gzip.decompress(data)
                root = ElementTree.fromstring(data)
            except (OSError, ValueError, EOFError, ElementTree.ParseError, zlib.error):
                continue
            tag = root.tag.rsplit("}", 1)[-1]
            if tag == "sitemapindex":
                entries = root.findall("{*}sitemap")
            elif tag == "urlset":
                entries = root.findall("{*}url")
            else:
                continue
            children = []
            for entry in entries:
                loc = entry.findtext("{*}loc", "").strip()
                if not loc:
                    continue
                try:
                    url = urljoin(current, loc)
                    parts = urlsplit(url)
                    if parts.scheme not in ("http", "https"):
                        continue
                except ValueError:
                    continue
                if tag == "sitemapindex":
                    path = unquote(parts.path).lower()
                    if url not in visited and not any(pattern in path for pattern in _NOISY_SITEMAPS):
                        visited.add(url)
                        has_hint = any(hint in path for hint in _CONTENT_HINTS)
                        children.append((has_hint, entry.findtext("{*}lastmod", "").strip(), url))
                else:
                    urls[url] = None
                    if len(urls) >= max_urls:
                        break
            children.sort(key=lambda child: child[:2], reverse=True)
            pending.extend(url for _, _, url in children)
        return list(urls)

    @staticmethod
    def url_to_keyword(url: str) -> str:
        segments = unquote(urlsplit(url).path).lower().strip("/").split("/")
        if _NOISY_SEGMENTS.intersection(segments):
            return ""
        slug = segments[-1]
        slug = re.sub(r"\.(?:html?|php|aspx?|shtml)$", "", slug)
        if slug in _NAV_SLUGS or (len(segments) == 1 and slug in _LANGUAGE_ROOTS):
            return ""
        words = re.sub(r"[-_/]+", " ", slug).split()
        if slug.isdigit() or len(slug) < 2 or len(words) > 7:
            return ""
        return " ".join(words)

    def collect(self, sites: list[dict[str, Any]], db: RadarDB | None = None) -> list[RawSignal]:
        signals = []
        discovered_at = datetime.now(UTC).isoformat()
        for site in sites:
            site_url = site["url"]
            urls = self.fetch_sitemap_urls(site_url, site.get("max_urls", 500))
            observation = "首次观察"
            if db is not None:
                if db.has_sitemap_snapshots(site_url):
                    observation = "后续快照首次发现"
                urls = db.record_sitemap_urls(site_url, urls)
            site_type = site.get("site_type")
            for url in urls:
                keyword = self.url_to_keyword(url)
                if keyword:
                    signals.append(RawSignal(
                        keyword, "sitemap_watcher",
                        site_type if site_type in VALID_SITE_TYPES else None,
                        url, discovered_at, {"observation": observation, "site_url": site_url, "site_name": site.get("name", "")}
                    ))
        return signals
