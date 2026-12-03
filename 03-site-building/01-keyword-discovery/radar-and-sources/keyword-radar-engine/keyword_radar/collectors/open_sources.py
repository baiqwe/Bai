"""Discover game and tool keywords from public feeds."""

from datetime import UTC, datetime, timedelta
from html import unescape
from http.client import HTTPException
import json
import re
from typing import Any
from urllib import request
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

from ..models import RawSignal

_STEAM_URL = "https://store.steampowered.com/api/featuredcategories/?cc=us&l=en"
_ROBLOX_SORTS_URL = (
    "https://apis.roblox.com/explore-api/v1/get-sorts"
    "?sessionId=00000000-0000-0000-0000-000000000000&device=computer&country=US"
)
_KYM_NEWS_RSS_URL = (
    "https://news.google.com/rss/search"
    "?q=site:knowyourmeme.com+when:14d&hl=en-US&gl=US&ceid=US:en"
)
_HN_URL = "https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&hitsPerPage=50"
_GITHUB_URL = "https://api.github.com/search/repositories"
_HN_PREFIX = re.compile(r"^show hn:\s*", re.I)
_HN_SEPARATOR = re.compile(r"\s+[-–—|]\s+|:\s+|,\s+|\s*\(")
_ROBLOX_BRACKET_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_ROBLOX_EVERGREEN_SKIP = frozenset({
    "adopt me", "blox fruits", "brookhaven", "brookhaven rp",
    "murder mystery 2", "doors", "pet simulator 99", "dress to impress",
    "royale high", "jailbreak", "blade ball", "bedwars", "fisch",
})
_KYM_EDITORIAL_PREFIX = re.compile(
    r"^(?:what\s+(?:is|are|does)|why\s+(?:is|are|did)|how\s+|cast\s+your\s+vote|who\s+is)\b",
    re.I,
)


class OpenSourceCollector:
    def __init__(self, timeout: int = 15, user_agent: str = "KeywordRadar/1.0"):
        self.timeout = timeout
        self.user_agent = user_agent

    def _json(self, url: str) -> dict[str, Any]:
        req = request.Request(url, headers={
            "User-Agent": self.user_agent, "Accept": "application/json",
        })
        with request.urlopen(req, timeout=self.timeout) as response:
            payload = json.load(response)
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object")
        return payload

    def collect_steam_trending(self, limit: int = 25) -> list[RawSignal]:
        if limit <= 0:
            return []
        payload = self._json(_STEAM_URL)
        discovered_at = datetime.now(UTC).isoformat()
        signals = []
        seen = set()
        for bucket in ("top_sellers", "new_releases", "coming_soon"):
            for item in (payload.get(bucket) or {}).get("items") or []:
                appid = item.get("id")
                name = " ".join((item.get("name") or "").split())
                if not appid or not name or appid in seen:
                    continue
                seen.add(appid)
                signals.append(RawSignal(
                    keyword=f"{name} wiki",
                    source="steam_trending",
                    site_type_hint="guide",
                    source_url=f"https://store.steampowered.com/app/{appid}/",
                    discovered_at=discovered_at,
                    raw_meta={"game_name": name, "steam_appid": appid, "bucket": bucket},
                ))
                if len(signals) >= limit:
                    return signals
        return signals

    def collect_hn_show(self, limit: int = 25) -> list[RawSignal]:
        if limit <= 0:
            return []
        payload = self._json(_HN_URL)
        discovered_at = datetime.now(UTC).isoformat()
        signals = []
        for hit in payload.get("hits") or []:
            title = unescape(hit.get("title") or "").strip()
            prefix = _HN_PREFIX.match(title)
            if not prefix:
                continue
            phrase = _HN_SEPARATOR.split(title[prefix.end():], maxsplit=1)[0]
            keyword = " ".join(phrase.split()).strip(" .!?")
            if not keyword or len(keyword.split()) > 7:
                continue
            story_id = hit.get("objectID")
            signals.append(RawSignal(
                keyword=keyword,
                source="hn_show",
                site_type_hint="tool",
                source_url=hit.get("url") or (
                    f"https://news.ycombinator.com/item?id={story_id}" if story_id else _HN_URL
                ),
                discovered_at=hit.get("created_at") or discovered_at,
                raw_meta={"title": title, "story_id": story_id},
            ))
            if len(signals) >= limit:
                break
        return signals

    def collect_community_requests(self) -> list[RawSignal]:
        params = urlencode({"tags": "ask_hn", "query": "tool to", "restrictSearchableAttributes": "title", "hitsPerPage": 50})
        payload = self._json(f"https://hn.algolia.com/api/v1/search_by_date?{params}")
        signals = []
        for hit in payload.get("hits") or []:
            title = unescape(hit.get("title") or "").strip()
            question = re.sub(r"^ask hn:\s*", "", title, flags=re.I)
            if not re.match(r"(?:any(?:one know)?|is there|looking for|what|which|need|a tool)\b", question, re.I):
                continue
            match = re.search(r"\b(?:tool|app|service) (?:for|to|that) (.+?)\??$", title, re.I)
            if not match or not hit.get("objectID"):
                continue
            signals.append(RawSignal(
                keyword=match[0].rstrip("?"), source="community_pain_point", site_type_hint="tool",
                source_url=f"https://news.ycombinator.com/item?id={hit['objectID']}",
                discovered_at=hit.get("created_at") or datetime.now(UTC).isoformat(),
                raw_meta={"demand_evidence": title},
            ))
        return signals

    def collect_github_recent_ai(self, limit: int = 25, days: int = 14) -> list[RawSignal]:
        if limit <= 0:
            return []
        now = datetime.now(UTC)
        cutoff = (now.date() - timedelta(days=days)).isoformat()
        params = urlencode({
            "q": f"ai OR generator OR converter created:>{cutoff}",
            "sort": "stars", "order": "desc", "per_page": 30,
        })
        signals = []
        for repo in self._json(f"{_GITHUB_URL}?{params}").get("items") or []:
            name = repo.get("name") or (repo.get("full_name") or "").rsplit("/", 1)[-1]
            keyword = " ".join(re.split(r"[-_\s]+", name.strip("-_ ")))
            if not keyword:
                continue
            signals.append(RawSignal(
                keyword=keyword,
                source="github_recent_ai",
                site_type_hint="tool",
                source_url=repo.get("html_url") or "",
                discovered_at=repo.get("created_at") or now.isoformat(),
                raw_meta={"stars": repo.get("stargazers_count", 0), "description": repo.get("description")},
            ))
            if len(signals) >= limit:
                break
        return signals

    def collect_roblox_trending(
        self,
        limit: int = 25,
        min_players: int = 500,
        sorts: tuple[str, ...] = ("up-and-coming", "top-trending"),
    ) -> list[RawSignal]:
        """Fetch rising/trending Roblox games via official Roblox Explore API."""
        if limit <= 0:
            return []
        payload = self._json(_ROBLOX_SORTS_URL)
        discovered_at = datetime.now(UTC).isoformat()
        signals: list[RawSignal] = []
        seen: set[str] = set()
        sort_map = {
            str(s.get("sortId") or "").lower(): s
            for s in (payload.get("sorts") or [])
            if isinstance(s, dict)
        }
        for sort_id in sorts:
            bucket = sort_map.get(sort_id.lower())
            if not bucket:
                continue
            for game in bucket.get("games") or []:
                if not isinstance(game, dict):
                    continue
                players = int(game.get("playerCount") or 0)
                if players < min_players:
                    continue
                raw_name = str(game.get("name") or "").strip()
                cleaned = _ROBLOX_BRACKET_RE.sub(" ", raw_name)
                cleaned = re.sub(r"[^\x20-\x7E]+", " ", cleaned)
                cleaned = re.sub(r"[!|]+", " ", cleaned)
                cleaned = " ".join(cleaned.split()).strip(" -:")
                if not cleaned or len(cleaned) < 3 or len(cleaned.split()) > 6:
                    continue
                norm = cleaned.lower()
                if norm in seen or norm in _ROBLOX_EVERGREEN_SKIP:
                    continue
                seen.add(norm)
                place_id = game.get("rootPlaceId") or game.get("universeId") or ""
                source_url = (
                    f"https://www.roblox.com/games/{place_id}/"
                    if place_id
                    else "https://www.roblox.com/charts"
                )
                signals.append(RawSignal(
                    keyword=f"{cleaned} wiki",
                    source="roblox_trending",
                    site_type_hint="guide",
                    source_url=source_url,
                    discovered_at=discovered_at,
                    raw_meta={
                        "game_name": cleaned,
                        "raw_name": raw_name,
                        "player_count": players,
                        "sort_id": sort_id,
                        "place_id": place_id,
                    },
                ))
                if len(signals) >= limit:
                    return signals
        return signals

    def collect_knowyourmeme_trending(self, limit: int = 20) -> list[RawSignal]:
        """Fetch recent KnowYourMeme viral entries via Google News RSS (bypasses direct IP blocks)."""
        if limit <= 0:
            return []
        req = request.Request(
            _KYM_NEWS_RSS_URL,
            headers={"User-Agent": self.user_agent, "Accept": "application/rss+xml, application/xml"},
        )
        with request.urlopen(req, timeout=self.timeout) as response:
            xml_bytes = response.read()
        root = ET.fromstring(xml_bytes)
        discovered_at = datetime.now(UTC).isoformat()
        signals: list[RawSignal] = []
        seen: set[str] = set()
        for item in root.findall(".//item"):
            full_title = unescape((item.findtext("title") or "").strip())
            if not full_title:
                continue
            title = re.sub(r"\s*[-–—|]\s*Know\s+Your\s+Meme\s*$", "", full_title, flags=re.I).strip()
            if not title or _KYM_EDITORIAL_PREFIX.match(title):
                continue
            # Keep primary entry name before slash or pipe
            primary = re.split(r"\s+/\s+|\s+\|\s+", title, maxsplit=1)[0].strip()
            primary = re.sub(r"\s*\([^)]*\)\s*", " ", primary).strip(" '\"-:")
            words = primary.split()
            if not primary or len(primary) < 3 or len(words) > 5:
                continue
            norm = primary.lower()
            if norm in seen:
                continue
            seen.add(norm)
            signals.append(RawSignal(
                keyword=primary,
                source="knowyourmeme_trending",
                site_type_hint="game",
                source_url=(item.findtext("link") or _KYM_NEWS_RSS_URL).strip(),
                discovered_at=discovered_at,
                raw_meta={
                    "full_title": full_title,
                    "pub_date": (item.findtext("pubDate") or "").strip(),
                },
            ))
            if len(signals) >= limit:
                break
        return signals

    def collect_all(self, sources: list[str] | None = None) -> list[RawSignal]:
        collectors = {
            "steam_trending": self.collect_steam_trending,
            "hn_show": self.collect_hn_show,
            "community_pain_point": self.collect_community_requests,
            "github_recent_ai": self.collect_github_recent_ai,
            "roblox_trending": self.collect_roblox_trending,
            "knowyourmeme_trending": self.collect_knowyourmeme_trending,
        }
        default_sources = (
            "steam_trending", "hn_show", "community_pain_point", "github_recent_ai",
        )
        signals = []
        for source in default_sources if sources is None else sources:
            collect = collectors.get(source)
            if collect is not None:
                try:
                    signals.extend(collect())
                except (OSError, HTTPException, ValueError, ET.ParseError):
                    continue
        return signals
