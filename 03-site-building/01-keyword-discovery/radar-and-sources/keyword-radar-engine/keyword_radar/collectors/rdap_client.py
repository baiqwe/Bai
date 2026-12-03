"""RDAP registration dates and domain availability."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from http.client import HTTPException
import json
import re
from typing import Any
from urllib import request
from urllib.error import HTTPError
from urllib.parse import urlsplit


def registrable_domain(domain: str) -> str:
    """Normalize a host or URL, including common multi-label country suffixes."""
    value = domain.strip()
    try:
        parts = urlsplit(value if "://" in value or value.startswith("//") else f"//{value}")
        host = (parts.hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
    except ValueError:
        return ""
    labels = host.split(".")
    if len(labels) < 2 or labels[-1].isdigit() or any(
        not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels
    ):
        return ""
    # The stdlib has no public suffix list. Cover common country second-level registrations.
    suffix_labels = 2 if len(labels[-1]) == 2 and labels[-2] in {
        "ac", "co", "com", "edu", "gov", "net", "org",
    } else 1
    return ".".join(labels[-suffix_labels - 1:]) if len(labels) > suffix_labels else ""


_REGISTRY_RDAP_BY_TLD: dict[str, str] = {
    "com": "https://rdap.verisign.com/com/v1/domain/",
    "net": "https://rdap.verisign.com/net/v1/domain/",
    "org": "https://rdap.publicinterestregistry.org/rdap/domain/",
    "app": "https://pubapi.registry.google/rdap/domain/",
    "dev": "https://pubapi.registry.google/rdap/domain/",
    "page": "https://pubapi.registry.google/rdap/domain/",
    "io": "https://rdap.identitydigital.services/rdap/domain/",
    "ai": "https://rdap.identitydigital.services/rdap/domain/",
    "me": "https://rdap.identitydigital.services/rdap/domain/",
    "fyi": "https://rdap.identitydigital.services/rdap/domain/",
    "live": "https://rdap.identitydigital.services/rdap/domain/",
    "games": "https://rdap.identitydigital.services/rdap/domain/",
    "tools": "https://rdap.identitydigital.services/rdap/domain/",
    "pro": "https://rdap.identitydigital.services/rdap/domain/",
    "online": "https://rdap.centralnic.com/online/domain/",
    "site": "https://rdap.centralnic.com/site/domain/",
    "tech": "https://rdap.centralnic.com/tech/domain/",
    "store": "https://rdap.centralnic.com/store/domain/",
    "xyz": "https://rdap.centralnic.com/xyz/domain/",
}


class RdapClient:
    def __init__(self, timeout: int = 8, user_agent: str = "KeywordRadar/1.0"):
        self.timeout = timeout
        self.user_agent = user_agent
        self._cache: dict[str, tuple[bool | None, date | None, str]] = {}

    def _fetch_rdap_json(self, url: str) -> tuple[dict[str, Any] | None, int | None, str]:
        req = request.Request(
            url,
            headers={"User-Agent": self.user_agent, "Accept": "application/rdap+json"},
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                payload = json.load(response)
            return (payload if isinstance(payload, dict) else None), 200, ""
        except HTTPError as exc:
            code = exc.code
            exc.close()
            return None, code, str(exc)
        except (OSError, HTTPException, ValueError) as exc:
            return None, None, str(exc) or type(exc).__name__

    def _lookup(self, root: str) -> tuple[bool | None, date | None, str]:
        tld = root.rsplit(".", 1)[-1].lower() if "." in root else ""
        urls: list[str] = []
        if tld in _REGISTRY_RDAP_BY_TLD:
            urls.append(f"{_REGISTRY_RDAP_BY_TLD[tld]}{root}")
        urls.append(f"https://rdap.org/domain/{root}")

        payload: dict[str, Any] | None = None
        last_err = ""
        for url in urls:
            data, code, err = self._fetch_rdap_json(url)
            if code == 404:
                return False, None, ""
            if data is not None:
                payload = data
                break
            last_err = err

        if payload is None:
            return None, None, last_err or "Invalid RDAP response"

        events = payload.get("events")
        if isinstance(events, list):
            for event in events:
                if isinstance(event, dict) and event.get("eventAction") in ("registration", "registered"):
                    try:
                        return True, date.fromisoformat(str(event.get("eventDate"))[:10]), ""
                    except ValueError:
                        continue
        return True, None, "RDAP registration date unavailable"

    def lookup_domain_age(self, domain: str, reference_date: date | None = None) -> dict[str, Any]:
        root = registrable_domain(domain)
        registered, registration_date, error = None, None, "Invalid domain"
        if root:
            if root not in self._cache:
                self._cache[root] = self._lookup(root)
            registered, registration_date, error = self._cache[root]

        ref = reference_date or datetime.now(UTC).date()
        return {
            "domain": root,
            "registered": registered,
            "registration_date": registration_date.isoformat() if registration_date is not None else "",
            "domain_age_days": max(0, (ref - registration_date).days) if registration_date is not None else None,
            "error": error,
        }

    def check_domain_saturation(self, domains: list[str], max_workers: int = 6) -> dict[str, Any]:
        roots = list(dict.fromkeys(filter(None, map(registrable_domain, domains))))
        with ThreadPoolExecutor(max_workers=max(1, max_workers)) as executor:
            results = list(executor.map(self.lookup_domain_age, roots))
        taken = [result["domain"] for result in results if result["registered"] is True]
        available = [result["domain"] for result in results if result["registered"] is False]
        checked = len(taken) + len(available)
        return {
            "checked": checked,
            "taken": len(taken),
            "available": len(available),
            "saturation_ratio": round(len(taken) / checked, 3) if checked else None,
            "taken_domains": taken,
            "available_domains": available,
        }
