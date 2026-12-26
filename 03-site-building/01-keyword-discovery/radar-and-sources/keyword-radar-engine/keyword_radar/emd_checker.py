"""6-TLD EMD squat checker with per-registry rate limiting and caching (fixes .app RDAP 429)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import json
import re
import socket
import threading
import time
from typing import Any
from urllib import request
from urllib.error import HTTPError
from urllib.parse import urlsplit

EMD_TLDS: tuple[str, ...] = ("com", "ai", "app", "video", "org", "me")

TLD_RDAP_ENDPOINTS: dict[str, str] = {
    "com": "https://rdap.verisign.com/com/v1/domain/",
    "ai": "https://rdap.identitydigital.services/rdap/domain/",
    "app": "https://pubapi.registry.google/rdap/domain/",
    "video": "https://rdap.identitydigital.services/rdap/domain/",
    "org": "https://rdap.publicinterestregistry.org/rdap/domain/",
    "me": "https://rdap.identitydigital.services/rdap/domain/",
}

# Minimum interval (seconds) between RDAP requests per registry host to prevent 429s
_HOST_MIN_INTERVAL: dict[str, float] = {
    "pubapi.registry.google": 0.45,
    "rdap.identitydigital.services": 0.20,
    "rdap.verisign.com": 0.15,
    "rdap.publicinterestregistry.org": 0.20,
}


def clean_emd_slug(term: str) -> str:
    t = re.sub(r"\b(trend|edit|template|generator|maker|online|free|tool|wiki|guide)\b", "", term or "", flags=re.I)
    s = re.sub(r"[^a-z0-9]+", "", t.lower())
    if len(s) >= 3:
        return s[:28]
    return re.sub(r"[^a-z0-9]+", "", (term or "").lower())[:28]


class EmdChecker:
    """Thread-safe 6-TLD EMD checker with DNS pre-check, per-registry rate limit, and caching."""

    def __init__(
        self,
        *,
        dns_timeout: float = 2.0,
        rdap_timeout: float = 6.0,
        max_workers: int = 12,
        user_agent: str = "KeywordRadar/1.0",
    ) -> None:
        self.dns_timeout = dns_timeout
        self.rdap_timeout = rdap_timeout
        self.max_workers = max(1, int(max_workers))
        self.user_agent = user_agent
        self._rdap_cache: dict[str, tuple[str, str | None]] = {}
        self._cache_lock = threading.Lock()
        self._host_locks: dict[str, threading.Lock] = {}
        self._host_last_ts: dict[str, float] = {}

    def _get_host_lock(self, host: str) -> threading.Lock:
        with self._cache_lock:
            if host not in self._host_locks:
                self._host_locks[host] = threading.Lock()
            return self._host_locks[host]

    def _check_dns_live(self, domain: str) -> bool:
        prev_timeout = socket.getdefaulttimeout()
        try:
            socket.setdefaulttimeout(self.dns_timeout)
            res = socket.getaddrinfo(domain, 443, type=socket.SOCK_STREAM)
            return bool(res)
        except OSError:
            return False
        finally:
            socket.setdefaulttimeout(prev_timeout)

    def _fetch_rdap_reg_date(self, domain: str, tld: str) -> tuple[str, str | None]:
        with self._cache_lock:
            if domain in self._rdap_cache:
                return self._rdap_cache[domain]

        base = TLD_RDAP_ENDPOINTS.get(tld)
        if not base:
            return "", None

        url = f"{base}{domain}"
        host = (urlsplit(url).hostname or "").lower()
        min_interval = _HOST_MIN_INTERVAL.get(host, 0.2)
        hlock = self._get_host_lock(host)

        reg_date = ""
        warn: str | None = None
        for attempt in range(2):
            with hlock:
                elapsed = time.monotonic() - self._host_last_ts.get(host, 0.0)
                if elapsed < min_interval:
                    time.sleep(min_interval - elapsed)
                self._host_last_ts[host] = time.monotonic()
                try:
                    req = request.Request(
                        url,
                        headers={"User-Agent": self.user_agent, "Accept": "application/rdap+json"},
                    )
                    with request.urlopen(req, timeout=self.rdap_timeout) as resp:
                        payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    for ev in payload.get("events") or []:
                        if isinstance(ev, dict) and ev.get("eventAction") in ("registration", "registered"):
                            m = re.match(r"(\d{4}-\d{2}-\d{2})", str(ev.get("eventDate") or ""))
                            if m:
                                reg_date = m.group(1)
                                break
                    warn = None
                    break
                except HTTPError as exc:
                    code = int(exc.code)
                    exc.close()
                    if code == 429 and attempt == 0:
                        time.sleep(1.0)
                        warn = f"RDAP 429 ({host})"
                        continue
                    if code != 404:
                        warn = f"RDAP HTTP {code} ({domain})"
                    break
                except Exception as exc:
                    warn = f"RDAP {type(exc).__name__} ({domain})"
                    break

        with self._cache_lock:
            self._rdap_cache[domain] = (reg_date, warn)
        return reg_date, warn

    def check_slug(self, slug: str, *, cutoff_7d_str: str | None = None) -> dict[str, Any]:
        if not slug or len(slug) < 3:
            return {
                "slug": slug,
                "com_taken": False,
                "live_count": 0,
                "recent_7d": 0,
                "live_tlds": [],
                "summary": "0/6 未抢注 (蓝海)",
                "warnings": [],
            }
        cutoff = cutoff_7d_str or (datetime.now(UTC) - timedelta(days=7)).strftime("%Y-%m-%d")
        hits: list[tuple[str, str]] = []
        warnings: list[str] = []

        for tld in EMD_TLDS:
            dom = f"{slug}.{tld}"
            if not self._check_dns_live(dom):
                continue
            reg, warn = self._fetch_rdap_reg_date(dom, tld)
            if warn:
                warnings.append(warn)
            hits.append((tld, reg))

        com_taken = any(t == "com" for t, _ in hits)
        recent_7d = sum(1 for _, reg in hits if reg and reg >= cutoff)
        live_tlds = [f".{t}({reg[5:]})" if reg else f".{t}" for t, reg in hits]
        summary = (
            f"{len(hits)}/6已解析 (近7天+{recent_7d}): {', '.join(live_tlds[:4])}"
            if hits
            else "0/6 未抢注 (蓝海)"
        )
        return {
            "slug": slug,
            "com_taken": com_taken,
            "live_count": len(hits),
            "recent_7d": recent_7d,
            "live_tlds": live_tlds,
            "summary": summary,
            "warnings": warnings,
        }

    def check_many(self, slugs: list[str], *, cutoff_7d_str: str | None = None) -> list[dict[str, Any]]:
        if not slugs:
            return []
        cutoff = cutoff_7d_str or (datetime.now(UTC) - timedelta(days=7)).strftime("%Y-%m-%d")
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            return list(pool.map(lambda s: self.check_slug(s, cutoff_7d_str=cutoff), slugs))
