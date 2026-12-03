"""PubSpy newly-registered & high-traffic domain signal collector."""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import html as html_lib
import json
import re
from typing import Any
import urllib.error
import urllib.request

from ..models import RawSignal, SiteType

DEFAULT_PUBSPY_URL = "https://pubspy-domains.indiegolden.com/"
_DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

_SLUG_TOKENS = (
    "calculators",
    "calculator",
    "generator",
    "converter",
    "formatter",
    "birthchart",
    "walkthrough",
    "unblocked",
    "handbook",
    "download",
    "scripts",
    "script",
    "puzzle",
    "daily",
    "games",
    "game",
    "guide",
    "codes",
    "wiki",
    "chart",
    "tools",
    "tool",
    "maker",
    "phase",
    "video",
    "free",
    "online",
    "play",
    "hub",
    "map",
    "app",
    "ai",
)

_GUIDE_TERMS = (
    "wiki",
    "guide",
    "codes",
    "tier list",
    "walkthrough",
    "patch notes",
    "handbook",
    "spawn",
    "map",
    "build",
    "builds",
    "leveling",
    "tips",
    "news",
    "script",
    "scripts",
)
_TOOL_TERMS = (
    "generator",
    "calculator",
    "calculators",
    "converter",
    "solver",
    "editor",
    "notepad",
    "checker",
    "formatter",
    "maker",
    "analyzer",
    "compressor",
    "translator",
    "upscaler",
    "chart",
    "downloader",
    "tool",
    "tools",
    "ai ",
    "ai-",
    "video",
    "hesapla",
)
_GAME_TERMS = (
    "game",
    "games",
    "play ",
    "puzzle",
    "sprunki",
    "riddler",
    "riddle",
    "quiz",
    "guess",
    "clicker",
    "idle",
    "multiplayer",
    "browser game",
    "wordle",
    "dub ",
    "trivia",
)


def _strip_html_text(raw: str, max_len: int = 160) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", raw)
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()[:max_len]


def _split_slug(slug: str) -> str:
    text = slug.lower().replace("_", "-")
    # Separate letters and trailing/embedded numbers, e.g. sprunkiphase7 -> sprunki phase 7
    text = re.sub(r"([a-z])(\d)", r"\1 \2", text)
    text = re.sub(r"(\d)([a-z])", r"\1 \2", text)
    parts = [p for p in re.split(r"[-\s]+", text) if p]
    expanded: list[str] = []
    for part in parts:
        tokens = _segment_token(part)
        expanded.extend(tokens)
    return re.sub(r"\s+", " ", " ".join(expanded)).strip()


def _segment_token(token: str) -> list[str]:
    if len(token) <= 4:
        return [token]
    for word in _SLUG_TOKENS:
        if token == word:
            return [token]
        if token.endswith(word) and len(token) > len(word) + 1:
            prefix = token[: -len(word)]
            return [*_segment_token(prefix), word]
        if token.startswith(word) and len(token) > len(word) + 1:
            suffix = token[len(word) :]
            return [word, *_segment_token(suffix)]
    return [token]


class PubSpyWatcher:
    """Collect newly registered / high-traffic domain keywords from PubSpy."""

    def __init__(
        self,
        url: str = DEFAULT_PUBSPY_URL,
        timeout: int = 15,
        user_agent: str = _DEFAULT_UA,
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.user_agent = user_agent

    def _fetch_text(self, url: str, timeout: int | None = None, max_bytes: int | None = None) -> tuple[int, str]:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
            status = getattr(resp, "status", 200) or 200
            raw = resp.read(max_bytes) if max_bytes else resp.read()
            return int(status), raw.decode("utf-8", errors="ignore")

    def parse_html(self, html_text: str) -> tuple[str, list[dict[str, Any]]]:
        """Extract snapshot date and deduplicated domain records from PubSpy HTML."""
        snap_match = re.search(r"<time[^>]*>(.*?)</time>", html_text, re.I | re.S)
        snapshot_date = _strip_html_text(snap_match.group(1), 32) if snap_match else ""

        data_match = re.search(
            r'<script[^>]*id=["\']csv-data["\'][^>]*>(.*?)</script>',
            html_text,
            re.I | re.S,
        )
        if not data_match:
            raise ValueError("PubSpy HTML does not contain #csv-data JSON payload")

        raw_rows = json.loads(data_match.group(1))
        by_domain: dict[str, dict[str, Any]] = {}
        for entry in raw_rows:
            if not isinstance(entry, list) or len(entry) < 6:
                continue
            domain = str(entry[0] or "").strip().lower()
            if not domain:
                continue
            publisher = str(entry[1] or "").strip()
            registered = str(entry[2] or "").strip()
            traffic_display = str(entry[3] or "").strip()
            raw_traffic = str(entry[4] or "").strip()
            month = str(entry[5] or "").strip()
            status = str(entry[10] or "").strip() if len(entry) > 10 else ""

            traffic_num = 0
            if traffic_display.endswith("/mo") and raw_traffic:
                try:
                    traffic_num = int(float(raw_traffic))
                except ValueError:
                    traffic_num = 0

            existing = by_domain.get(domain)
            if existing is None:
                by_domain[domain] = {
                    "domain": domain,
                    "registered": registered,
                    "traffic_display": traffic_display or "N/A",
                    "traffic_num": traffic_num,
                    "month": month,
                    "status": status,
                    "publishers": [publisher] if publisher else [],
                }
            else:
                if publisher and publisher not in existing["publishers"]:
                    existing["publishers"].append(publisher)
                if registered and (not existing["registered"] or registered > existing["registered"]):
                    existing["registered"] = registered
                if traffic_num > existing["traffic_num"]:
                    existing["traffic_num"] = traffic_num
                    existing["traffic_display"] = traffic_display or existing["traffic_display"]
                    existing["month"] = month or existing["month"]
                if status and existing["status"] != "fresh":
                    existing["status"] = status

        return snapshot_date, list(by_domain.values())

    def fetch_entries(self) -> tuple[str, list[dict[str, Any]]]:
        """Fetch and parse PubSpy directory page."""
        _, html_text = self._fetch_text(self.url, timeout=self.timeout)
        return self.parse_html(html_text)

    def probe_homepage(self, domain: str) -> dict[str, Any]:
        """Fetch public homepage title, meta description, and h1 for keyword/intent enrichment."""
        target = f"https://{domain}/"
        try:
            status, body = self._fetch_text(
                target,
                timeout=min(self.timeout, 8),
                max_bytes=120_000,
            )
        except urllib.error.HTTPError as exc:
            return {"http_status": int(exc.code), "title": "", "description": "", "h1": ""}
        except Exception as exc:
            return {"http_status": 0, "title": "", "description": "", "h1": "", "error": str(exc)[:100]}

        title_m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        desc_m = re.search(
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
            body,
            re.I | re.S,
        )
        if not desc_m:
            desc_m = re.search(
                r'<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']description["\']',
                body,
                re.I | re.S,
            )
        h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.I | re.S)

        return {
            "http_status": status,
            "title": _strip_html_text(title_m.group(1)) if title_m else "",
            "description": _strip_html_text(desc_m.group(1), 220) if desc_m else "",
            "h1": _strip_html_text(h1_m.group(1)) if h1_m else "",
        }

    @staticmethod
    def domain_to_keyword(domain: str, title: str = "", h1: str = "") -> str:
        """Derive a clean search keyword from homepage title/h1 or domain slug."""
        root = domain.lower().split(".")[0]
        slug_kw = _split_slug(root)

        for candidate_title in (h1.strip(), title.strip()):
            if not candidate_title or candidate_title.lower().startswith(
                ("http ", "just a moment", "attention required", "403", "404")
            ):
                continue
            if re.search(r"[.!?](?:\s|$)", candidate_title):
                continue
            # Take primary segment before brand/tagline separators
            seg = re.split(r"\s*(?:\||—|–|·|:| - )\s*", candidate_title)[0].strip()
            seg = re.sub(r"\b(free online|play free|official|home)\b", "", seg, flags=re.I).strip(" -|:")
            # Keep concise English/CJK title phrases (avoid full sentences)
            if 2 <= len(seg) <= 48 and len(seg.split()) <= 5:
                # Ignore titles that are literally just the raw domain
                if seg.lower().replace(" ", "") != domain.lower().replace(".", ""):
                    return re.sub(r"\s+", " ", seg).lower()

        return slug_kw

    @staticmethod
    def infer_site_type(
        domain: str,
        title: str = "",
        description: str = "",
        h1: str = "",
    ) -> SiteType | None:
        """Infer `game` / `tool` / `guide` from TLD, domain slug, and homepage copy."""
        dom = domain.lower()
        haystack = " ".join([dom, _split_slug(dom.split(".")[0]), title.lower(), description.lower(), h1.lower()])

        if dom.endswith(".wiki"):
            return "guide"
        if dom.endswith(".games"):
            return "game"

        guide_hits = sum(1 for t in _GUIDE_TERMS if t in haystack)
        tool_hits = sum(1 for t in _TOOL_TERMS if t in haystack)
        game_hits = sum(1 for t in _GAME_TERMS if t in haystack)

        if max(guide_hits, tool_hits, game_hits) == 0:
            return None
        if guide_hits >= tool_hits and guide_hits >= game_hits:
            return "guide"
        if tool_hits >= game_hits:
            return "tool"
        return "game"

    def find_prolific_publishers(
        self, days_active: int = 90, min_traffic_anchor: int = 5000,
        recent_days: int = 30, limit: int = 40, probe_top: int = 25,
    ) -> list[RawSignal]:
        """Find recent domains from publishers with demonstrated traffic."""
        snapshot_date, entries = self.fetch_entries()
        try:
            anchor = date.fromisoformat(snapshot_date)
        except ValueError:
            anchor = date.today()
        anchor_iso = anchor.isoformat()
        active_cutoff = (anchor - timedelta(days=days_active)).isoformat()
        recent_cutoff = (anchor - timedelta(days=recent_days)).isoformat()
        high_traffic = defaultdict(set)
        active = defaultdict(set)
        for item in entries:
            traffic = item.get("traffic_num", 0)
            registered = item.get("registered", "")
            for publisher in item.get("publishers", []):
                if not publisher.startswith("pub-"):
                    continue
                if traffic >= min_traffic_anchor:
                    high_traffic[publisher].add(item["domain"])
                if traffic > 0 and active_cutoff <= registered <= anchor_iso:
                    active[publisher].add(item["domain"])

        proven = set(high_traffic) | {pub for pub, domains in active.items() if len(domains) >= 2}
        candidates = []
        for item in entries:
            if not recent_cutoff <= item.get("registered", "") <= anchor_iso:
                continue
            matched = proven.intersection(item.get("publishers", []))
            if matched:
                candidates.append({
                    **item,
                    "matched_publishers": sorted(matched),
                    "anchor_domains": sorted(set().union(*(
                        high_traffic.get(pub) or active[pub] for pub in matched
                    ))),
                })
        candidates.sort(key=lambda item: (item["registered"], item.get("traffic_num", 0)), reverse=True)
        return self._emit_signals(
            candidates[:max(0, limit)], snapshot_date, recent_cutoff, limit, probe_top,
            source="pubspy_publisher_cluster",
        )

    def collect(
        self,
        days: int = 30,
        min_traffic: int = 0,
        limit: int = 60,
        probe_top: int = 40,
        site_type: SiteType | None = None,
        anchor_to_snapshot: bool = True,
        exclude_domains: set[str] | None = None,
    ) -> list[RawSignal]:
        """Collect newly-registered domains from PubSpy within `days` and emit `RawSignal`s."""
        snapshot_date, entries = self.fetch_entries()

        anchor = date.today()
        if anchor_to_snapshot and re.fullmatch(r"\d{4}-\d{2}-\d{2}", snapshot_date):
            anchor = datetime.strptime(snapshot_date, "%Y-%m-%d").date()
        cutoff_iso = (anchor - timedelta(days=max(1, days))).strftime("%Y-%m-%d")

        filtered: list[dict[str, Any]] = []
        excluded = {d.lower() for d in (exclude_domains or set())}
        for item in entries:
            reg = item.get("registered", "")
            if not reg or reg < cutoff_iso:
                continue
            if item.get("traffic_num", 0) < min_traffic:
                continue
            if item["domain"] in excluded:
                continue
            filtered.append(item)

        filtered.sort(
            key=lambda x: (
                int(x.get("traffic_num", 0)),
                x.get("registered", ""),
            ),
            reverse=True,
        )

        # If filtering by site_type, inspect a wider window before trimming to `limit`
        pre_cap = len(filtered) if site_type is not None else limit
        return self._emit_signals(filtered[:pre_cap], snapshot_date, cutoff_iso, limit, probe_top, site_type)

    def _emit_signals(
        self, candidates: list[dict[str, Any]], snapshot_date: str, cutoff_iso: str,
        limit: int, probe_top: int, site_type: SiteType | None = None, source: str = "pubspy_watcher",
    ) -> list[RawSignal]:
        if limit <= 0:
            return []
        probed_map: dict[str, dict[str, Any]] = {}
        to_probe = candidates[: max(0, probe_top)]
        if to_probe:
            with ThreadPoolExecutor(max_workers=min(8, len(to_probe))) as pool:
                results = list(pool.map(lambda c: self.probe_homepage(c["domain"]), to_probe))
            for item, meta in zip(to_probe, results):
                probed_map[item["domain"]] = meta

        signals: list[RawSignal] = []
        for item in candidates:
            domain = item["domain"]
            meta = probed_map.get(domain, {})
            title = str(meta.get("title", ""))
            desc = str(meta.get("description", ""))
            h1 = str(meta.get("h1", ""))

            inferred_type = self.infer_site_type(domain, title=title, description=desc, h1=h1)
            if site_type is not None and inferred_type != site_type:
                continue

            kw = self.domain_to_keyword(domain, title=title, h1=h1)
            if not kw:
                continue

            signals.append(
                RawSignal(
                    keyword=kw,
                    source=source,
                    site_type_hint=inferred_type,
                    source_url=f"https://{domain}/",
                    discovered_at=item.get("registered", ""),
                    raw_meta={
                        "domain": domain,
                        "registered": item.get("registered", ""),
                        "traffic_display": item.get("traffic_display", "N/A"),
                        "traffic_num": item.get("traffic_num", 0),
                        "month": item.get("month", ""),
                        "publishers": item.get("publishers", []),
                        "snapshot_date": snapshot_date,
                        "cutoff_date": cutoff_iso,
                        "http_status": meta.get("http_status"),
                        "title": title,
                        "description": desc,
                        "h1": h1,
                        **{key: item[key] for key in ("matched_publishers", "anchor_domains") if key in item},
                    },
                )
            )
            if len(signals) >= limit:
                break

        return signals
