"""Find candidate keywords in peer sites' sitemaps."""

from datetime import UTC, datetime
import re
from urllib.parse import urlsplit

from ..db import RadarDB
from ..models import RawSignal, SerpSnapshot, SiteType
from .sitemap_watcher import SitemapWatcher

_MEGA_ROOTS = {
    "google.com", "youtube.com", "wikipedia.org", "reddit.com", "amazon.com",
    "github.com", "facebook.com", "x.com", "instagram.com", "tiktok.com",
    "fandom.com", "ign.com", "canva.com", "adobe.com", "apple.com",
    "microsoft.com", "steampowered.com",
}


def _peer_host(domain: str) -> str:
    domain = domain.strip().lower().rstrip(".").removeprefix("www.")
    if not re.fullmatch(r"[\w-]+(?:\.[\w-]+)+", domain):
        return ""
    if any(domain == root or domain.endswith(f".{root}") for root in _MEGA_ROOTS):
        return ""
    return domain


class ComboLoopCollector:
    def __init__(self, sitemap_watcher: SitemapWatcher | None = None, timeout: int = 15):
        self.sitemap_watcher = sitemap_watcher if sitemap_watcher is not None else SitemapWatcher(timeout=timeout)

    @staticmethod
    def extract_peer_domains(snapshots: list[SerpSnapshot], top_n_per_serp: int = 3) -> list[str]:
        domains = {}
        for snapshot in snapshots:
            top_items = sorted(snapshot.items, key=lambda item: item.position)[:max(0, top_n_per_serp)]
            for item in top_items:
                try:
                    domain = _peer_host(item.domain or urlsplit(item.url).hostname or "")
                except ValueError:
                    continue
                if domain:
                    domains[domain] = None
        return list(domains)

    def collect_from_domains(
        self, domains: list[str], db: RadarDB | None = None, site_type_hint: SiteType | None = None,
        max_urls_per_site: int = 50,
    ) -> list[RawSignal]:
        if max_urls_per_site <= 0:
            return []
        signals = []
        discovered_at = datetime.now(UTC).isoformat()
        for domain in dict.fromkeys(map(_peer_host, domains)):
            if not domain:
                continue
            primary_url = f"https://{domain}/sitemap.xml"
            sitemap_url = primary_url
            urls = self.sitemap_watcher.fetch_sitemap_urls(sitemap_url, max_urls_per_site)
            if not urls:
                sitemap_url = f"https://{domain}/sitemap_index.xml"
                urls = self.sitemap_watcher.fetch_sitemap_urls(sitemap_url, max_urls_per_site)
            urls = list(dict.fromkeys(urls))[:max_urls_per_site]
            if db is not None and urls:
                urls = db.record_sitemap_urls(primary_url, urls)
            for url in urls:
                keyword = SitemapWatcher.url_to_keyword(url)
                if keyword:
                    signals.append(RawSignal(
                        keyword=keyword, source="combo_loop", site_type_hint=site_type_hint,
                        source_url=url, discovered_at=discovered_at,
                        raw_meta={"domain": domain, "site_url": sitemap_url},
                    ))
        return signals
