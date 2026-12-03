"""Official Ahrefs free Domain Rating (DR) API client with rate limiting and SQLite cache.

Endpoint: GET https://api.ahrefs.com/v3/public/domain-rating-free?target=<domain>
Free tier: 0 API units consumed, 60 requests/minute global limit.
Attribution required when displaying externally: "Domain Rating by Ahrefs".
"""

from __future__ import annotations

from http.client import HTTPException
import json
import threading
import time
from typing import Any
from urllib import parse, request
from urllib.error import HTTPError

from .rdap_client import registrable_domain

AHREFS_DR_FREE_URL = "https://api.ahrefs.com/v3/public/domain-rating-free"
AHREFS_ATTRIBUTION = "Domain Rating by Ahrefs"


class AhrefsDrClient:
    """Rate-limited, cached client for Ahrefs' official free Domain Rating endpoint."""

    def __init__(
        self,
        api_key: str = "",
        db: Any | None = None,
        timeout: int = 15,
        user_agent: str = "KeywordRadar/1.0",
        min_interval_sec: float = 1.05,
        version: str = "dr3",
        max_retries: int = 3,
        cache_days: int = 30,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.db = db
        self.timeout = timeout
        self.user_agent = user_agent
        self.min_interval_sec = max(0.0, float(min_interval_sec))
        self.version = version if version in ("dr3", "dr4") else "dr3"
        self.max_retries = max(0, int(max_retries))
        self.cache_days = max(1, int(cache_days))
        self._mem_cache: dict[str, float | None] = {}
        self._lock = threading.Lock()
        self._last_request_ts: float = 0.0

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _wait_rate_limit(self) -> None:
        if self.min_interval_sec <= 0:
            return
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_request_ts
            if self._last_request_ts > 0 and elapsed < self.min_interval_sec:
                time.sleep(self.min_interval_sec - elapsed)
            self._last_request_ts = time.monotonic()

    @staticmethod
    def _extract_dr_value(payload: Any) -> float | None:
        if not isinstance(payload, dict):
            return None
        val = payload.get("domain_rating")
        if isinstance(val, dict):
            val = val.get("domain_rating")
        if val is None:
            return None
        try:
            return round(float(val), 1)
        except (TypeError, ValueError):
            return None

    def fetch_domain_rating(self, domain: str, use_cache: bool = True) -> dict[str, Any]:
        """Fetch official Ahrefs DR for a single domain or URL."""
        root = registrable_domain(domain)
        if not root:
            return {
                "domain": "",
                "domain_rating": None,
                "cached": False,
                "version": self.version,
                "error": "Invalid domain",
                "attribution": AHREFS_ATTRIBUTION,
            }

        if use_cache:
            if root in self._mem_cache:
                return {
                    "domain": root,
                    "domain_rating": self._mem_cache[root],
                    "cached": True,
                    "version": self.version,
                    "error": "",
                    "attribution": AHREFS_ATTRIBUTION,
                }
            if self.db is not None and hasattr(self.db, "get_cached_dr"):
                hit, cached_val = self.db.get_cached_dr(
                    root, max_age_days=self.cache_days, version=self.version
                )
                if hit:
                    self._mem_cache[root] = cached_val
                    return {
                        "domain": root,
                        "domain_rating": cached_val,
                        "cached": True,
                        "version": self.version,
                        "error": "",
                        "attribution": AHREFS_ATTRIBUTION,
                    }

        if not self.configured:
            return {
                "domain": root,
                "domain_rating": None,
                "cached": False,
                "version": self.version,
                "error": "AHREFS_API_KEY not configured",
                "attribution": AHREFS_ATTRIBUTION,
            }

        params = parse.urlencode(
            {"target": root, "version": self.version, "output": "json"}
        )
        url = f"{AHREFS_DR_FREE_URL}?{params}"
        req = request.Request(
            url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
                "User-Agent": self.user_agent,
            },
        )

        last_err = ""
        for attempt in range(self.max_retries + 1):
            self._wait_rate_limit()
            try:
                with request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.load(resp)
                dr_val = self._extract_dr_value(payload)
                if dr_val is None:
                    return {
                        "domain": root,
                        "domain_rating": None,
                        "cached": False,
                        "version": self.version,
                        "error": "Missing domain_rating in Ahrefs response",
                        "attribution": AHREFS_ATTRIBUTION,
                    }
                self._mem_cache[root] = dr_val
                if self.db is not None and hasattr(self.db, "save_cached_dr"):
                    self.db.save_cached_dr(root, dr_val, version=self.version)
                return {
                    "domain": root,
                    "domain_rating": dr_val,
                    "cached": False,
                    "version": self.version,
                    "error": "",
                    "attribution": AHREFS_ATTRIBUTION,
                }
            except HTTPError as exc:
                code = exc.code
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                exc.close()
                if code == 429 and attempt < self.max_retries:
                    delay = float(retry_after) if (retry_after and retry_after.isdigit()) else min(10.0, 2.0 * (attempt + 1))
                    time.sleep(delay)
                    last_err = "HTTP 429 rate limited"
                    continue
                last_err = f"Ahrefs HTTP {code}"
                break
            except (OSError, HTTPException, ValueError) as exc:
                last_err = str(exc) or type(exc).__name__
                break

        return {
            "domain": root,
            "domain_rating": None,
            "cached": False,
            "version": self.version,
            "error": last_err,
            "attribution": AHREFS_ATTRIBUTION,
        }

    def fetch_batch(
        self, domains: list[str], use_cache: bool = True
    ) -> dict[str, float | None]:
        """Deduplicate root domains and fetch DR respecting Ahrefs 60 req/min limit."""
        roots = list(dict.fromkeys(filter(None, (registrable_domain(d) for d in domains))))
        results: dict[str, float | None] = {}
        for root in roots:
            res = self.fetch_domain_rating(root, use_cache=use_cache)
            results[root] = res["domain_rating"]
        return results
