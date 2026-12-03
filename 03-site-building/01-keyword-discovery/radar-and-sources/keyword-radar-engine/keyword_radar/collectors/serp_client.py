"""Google search snapshots, intent heuristics, and autocomplete."""

import base64
from dataclasses import replace
from datetime import UTC, datetime
import json
import re
from typing import Any, NotRequired, TypedDict
from urllib import request
from urllib.parse import unquote, urlencode, urlsplit

from ..db import RadarDB
from ..models import LOCKED_SLOT_DOMAINS, MEGA_DOMAINS as _MEGA_DOMAINS, PageIntent, SerpItem, SerpSnapshot
from .rdap_client import RdapClient, registrable_domain

_DEFAULT_NUM_RESULTS = 20
_GAP_PLATFORMS = {"reddit.com", "quora.com", "youtube.com", "youtu.be", "tiktok.com", "vimeo.com"}
_LOCKED_PLATFORM_DOMAINS = _GAP_PLATFORMS | LOCKED_SLOT_DOMAINS
_FORUM_SOCIAL_PLATFORMS = {
    "facebook.com", "instagram.com", "linkedin.com", "pinterest.com", "x.com", "twitter.com",
    "stackoverflow.com", "stackexchange.com", "discord.com", "threads.net",
}
_BIG_DOMAINS = _MEGA_DOMAINS | _GAP_PLATFORMS
_FORUM_PATH = re.compile(r"/(?:forums?|threads?|discussions?)(?:/|$)", re.IGNORECASE)



class AutocompleteMatrix(TypedDict):
    base: list[str]
    modifiers: dict[str, list[str]]
    unique: list[str]
    youtube: NotRequired[list[str]]


def _result_count(*values: Any) -> int | None:
    for value in values:
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        if isinstance(value, str):
            digits = re.sub(r"[,\s]", "", value)
            if re.fullmatch(r"[0-9]+", digits):
                return int(digits)
    return None


def _intent(domain: str, path: str, title: str, snippet: str) -> PageIntent:
    text = f"{unquote(path)} {title} {snippet}".lower().replace("-", " ")
    if domain in {"youtu.be", "youtube.com", "vimeo.com", "tiktok.com"} or re.search(
        r"\b(?:watch video|video tutorial)\b", text
    ):
        return "video"
    if domain in {"play.google.com", "apps.apple.com", "apkpure.com", "softonic.com"} or re.search(
        r"\b(?:download|apk|app store)\b", text
    ):
        return "download_or_app"
    if re.search(r"\b(?:wiki|guides?|walkthrough|how to|tutorial|cheats|wikipedia|fandom)\b",
                 f"{domain} {text}"):
        return "guide_wiki"
    if domain in {"poki.com", "crazygames.com", "itch.io"} or re.search(
        r"\b(?:play|games?|unblocked)\b", text
    ):
        return "playable_game"
    if re.search(r"\b(?:tools?|generator|converter|calculator|editor|checker|maker)\b", text):
        return "online_tool"
    return "unknown"


def _is_dedicated(keyword: str, domain: str, path: str, title: str) -> bool:
    tokens = [t for t in re.findall(r"[a-z0-9]+", keyword.lower()) if len(t) >= 2]
    if not tokens:
        return False
    compact_kw = "".join(tokens)
    dom_stem = domain.lower().split(".")[0].replace("-", "")
    if compact_kw and compact_kw in dom_stem:
        return True
    slug_text = re.sub(r"[-_/]+", " ", unquote(path).lower())
    title_low = title.lower()
    if all(t in title_low for t in tokens):
        # Dedicated if keyword leads the title or path slug matches closely
        if title_low.strip().startswith(" ".join(tokens)) or all(t in slug_text for t in tokens):
            return True
    return False


def _items(rows: list[dict[str, Any]], keyword: str = "") -> list[SerpItem]:
    items = []
    for index, row in enumerate(rows, start=1):
        url = row.get("link") or row.get("url")
        if not url:
            continue
        try:
            parts = urlsplit(url)
            domain = (parts.hostname or row.get("domain") or "").lower().removeprefix("www.")
        except ValueError:
            continue
        title = row.get("title") or ""
        snippet = row.get("snippet") or row.get("description") or ""
        items.append(SerpItem(
            position=int(row.get("position") or row.get("rank_group") or index),
            title=title, url=url, domain=domain, snippet=snippet,
            is_homepage=parts.path in ("", "/"),
            detected_intent=_intent(domain, parts.path, title, snippet),
            is_dedicated_page=_is_dedicated(keyword, domain, parts.path, title) if keyword else False,
        ))
    return items


def _has_intent_gap(item: SerpItem, root: str) -> bool:
    if root in _GAP_PLATFORMS or root.endswith(".gov"):
        return True
    return item.detected_intent in {"video", "unknown"} and (
        root in _FORUM_SOCIAL_PLATFORMS or bool(_FORUM_PATH.search(urlsplit(item.url).path))
    )


class SerpClient:
    def __init__(
        self, serper_api_key: str = "", serpapi_key: str = "", dataforseo_login: str = "",
        dataforseo_password: str = "", db: RadarDB | None = None, timeout: int = 15
    ):
        self.serper_api_key = serper_api_key
        self.serpapi_key = serpapi_key
        self.dataforseo_login = dataforseo_login
        self.dataforseo_password = dataforseo_password
        self.db = db
        self.timeout = timeout
        self._rdap: RdapClient | None = None

    def _json(self, url: str, body: Any = None, headers: dict[str, str] | None = None) -> Any:
        req = request.Request(url, headers={"User-Agent": "KeywordRadar/1.0", **(headers or {})})
        if body is not None:
            req.data = json.dumps(body).encode("utf-8")
            req.add_header("Content-Type", "application/json")
        with request.urlopen(req, timeout=self.timeout) as response:
            return json.load(response)

    def _dataforseo(self, keyword: str, country: str, language: str, num_results: int) -> dict[str, Any]:
        credentials = f"{self.dataforseo_login}:{self.dataforseo_password}".encode()
        headers = {"Authorization": "Basic " + base64.b64encode(credentials).decode("ascii")}
        endpoint = "https://api.dataforseo.com/v3/serp/google/organic"
        location_code = 2840
        if country.upper() != "US":
            locations = self._json(f"https://api.dataforseo.com/v3/serp/google/locations/{country.lower()}", headers=headers)
            location = next(
                (row for task in locations.get("tasks") or [] for row in task.get("result") or []
                 if row.get("location_type") == "Country" and row.get("country_iso_code") == country.upper()),
                None,
            )
            if location is None:
                raise ValueError(f"DataForSEO has no country location for {country}")
            location_code = location["location_code"]
        payload = self._json(f"{endpoint}/live/advanced", [{
            "keyword": keyword, "location_code": location_code, "language_code": language.lower(),
            "depth": num_results,
        }], headers)
        tasks = payload.get("tasks") or []
        if not tasks or tasks[0].get("status_code") != 20000:
            raise ValueError("DataForSEO returned a Google search error")
        results = tasks[0].get("result") or []
        rows = [item for result in results for item in result.get("items") or []]
        return {
            "allintitle_count": _result_count(*(result.get("se_results_count") for result in results)),
            "has_answer_box": any(
                row.get("type") in {"answer_box", "knowledge_graph", "weather", "calculator"}
                for row in rows
            ),
            "organic": [row for row in rows if row.get("type") == "organic"],
            "related": [
                text for row in rows if row.get("type") == "related_searches"
                for text in row.get("items") or [] if isinstance(text, str)
            ],
            "questions": [
                item["title"] for row in rows if row.get("type") == "people_also_ask"
                for item in row.get("items") or [] if item.get("title")
            ],
        }

    def search(
        self, keyword: str, country: str = "US", language: str = "en", use_cache: bool = True,
        num_results: int = _DEFAULT_NUM_RESULTS, enrich_domain_age: bool = False,
        *, allintitle_count: int | None = None,
    ) -> SerpSnapshot:
        if self.db is not None and use_cache:
            cached = self.db.get_cached_serp(keyword)
            if cached is not None:
                if (cached.country.upper(), cached.language.lower()) != (country.upper(), language.lower()):
                    cached = self.db._cached_serp(keyword, 24, country.upper(), language.lower())
                if cached is not None and (
                    num_results == _DEFAULT_NUM_RESULTS or len(cached.items) >= num_results
                ):
                    snapshot = self._with_board_metrics(
                        replace(cached, items=cached.items[:num_results]), enrich_domain_age
                    )
                    if len(snapshot.items) < len(cached.items):
                        snapshot = self._with_item_counts(snapshot)
                    elif enrich_domain_age:
                        self.db.save_serp(snapshot)
                    return snapshot if allintitle_count is None else replace(snapshot, allintitle_count=allintitle_count)

        if self.serper_api_key:
            provider = "serper"
            payload = self._json(
                "https://google.serper.dev/search",
                {"q": keyword, "gl": country.lower(), "hl": language.lower(), "num": num_results},
                {"X-API-KEY": self.serper_api_key}
            )
            organic = payload.get("organic") or []
            related = [row["query"] for row in payload.get("relatedSearches") or [] if row.get("query")]
            questions = [row["question"] for row in payload.get("peopleAlsoAsk") or [] if row.get("question")]
            has_answer_box = bool(payload.get("answerBox") or payload.get("knowledgeGraph") or payload.get("sportsResults"))
            search_parameters = payload.get("searchParameters") or {}
            provider_count = _result_count(
                (payload.get("searchInformation") or {}).get("totalResults"),
                search_parameters.get("totalResults"), search_parameters.get("count"), payload.get("count"),
            )
        elif self.serpapi_key:
            provider = "serpapi"
            params = urlencode({
                "engine": "google", "q": keyword, "gl": country.lower(),
                "hl": language.lower(), "api_key": self.serpapi_key, "num": num_results,
            })
            payload = self._json("https://serpapi.com/search.json?" + params)
            organic = payload.get("organic_results") or []
            related = [row["query"] for row in payload.get("related_searches") or [] if row.get("query")]
            questions = [row["question"] for row in payload.get("related_questions") or [] if row.get("question")]
            has_answer_box = bool(payload.get("answer_box") or payload.get("knowledge_graph") or payload.get("sports_results") or payload.get("ai_overview"))
            provider_count = _result_count((payload.get("search_information") or {}).get("total_results"))
        elif self.dataforseo_login and self.dataforseo_password:
            provider = "dataforseo"
            payload = self._dataforseo(keyword, country, language, num_results)
            organic, related, questions = payload["organic"], payload["related"], payload["questions"]
            has_answer_box = payload.get("has_answer_box", False)
            provider_count = payload.get("allintitle_count")
        else:
            return SerpSnapshot(keyword=keyword, country=country, language=language, provider="unconfigured",
                                allintitle_count=allintitle_count, top_n_fetched=0,
                                weak_domain_homepages_count=0, strong_domain_homepages_count=0)
        if payload.get("error") or payload.get("statusCode", 200) >= 400:
            raise ValueError(f"{provider} returned a Google search error")
        parsed_items = _items(organic, keyword=keyword)[:num_results]
        snapshot = SerpSnapshot(
            keyword=keyword, country=country, language=language, provider=provider, items=parsed_items,
            related_searches=related, people_also_ask=questions, fetched_at=datetime.now(UTC).isoformat(),
            allintitle_count=allintitle_count if allintitle_count is not None else provider_count,
            has_answer_box=has_answer_box,
        )
        snapshot = self._with_board_metrics(self._with_item_counts(snapshot), enrich_domain_age)
        # Preserve the default search depth in the shared, locale-keyed cache.
        if self.db is not None and (
            num_results == _DEFAULT_NUM_RESULTS or len(parsed_items) >= _DEFAULT_NUM_RESULTS
        ):
            self.db.save_serp(snapshot)
        return snapshot

    @staticmethod
    def _with_item_counts(snapshot: SerpSnapshot) -> SerpSnapshot:
        return replace(
            snapshot,
            dedicated_pages_count=sum(item.is_dedicated_page for item in snapshot.items),
            inner_candidates_count=(
                sum(not item.is_homepage and not item.is_dedicated_page for item in snapshot.items)
                + len(snapshot.related_searches) + len(snapshot.people_also_ask)
            ),
        )

    def _with_board_metrics(self, snapshot: SerpSnapshot, enrich_domain_age: bool) -> SerpSnapshot:
        items = snapshot.items
        roots = [registrable_domain(item.domain) for item in items]
        if enrich_domain_age:
            lookup_roots = dict.fromkeys(
                root for index, (item, root) in enumerate(zip(items, roots))
                if root and (index < 10 or item.is_homepage) and root not in _BIG_DOMAINS and item.domain_age_days is None
            )
            if lookup_roots:
                if self._rdap is None:
                    self._rdap = RdapClient(timeout=min(self.timeout, 6))
                ages = {root: self._rdap.lookup_domain_age(root)["domain_age_days"] for root in lookup_roots}
                items = [
                    replace(item, domain_age_days=ages[root])
                    if item.domain_age_days is None and root in ages else item
                    for item, root in zip(items, roots)
                ]
        ranked = list(zip(items, roots))
        homepage_ages = [
            item.domain_age_days for item, root in ranked[:20]
            if root and item.is_homepage and root not in _BIG_DOMAINS and item.domain_age_days is not None
        ]
        top10 = ranked[:10]
        dedicated_homepages = sum(
            item.is_homepage and item.is_dedicated_page and bool(root) and root not in _BIG_DOMAINS
            for item, root in top10
        )
        mega_inner_pages = sum(not item.is_homepage and root in _BIG_DOMAINS for item, root in top10)
        locked_slots = sum(
            1
            for item, root in top10
            if (root in _LOCKED_PLATFORM_DOMAINS)
            or (item.domain.lower() in _LOCKED_PLATFORM_DOMAINS)
            or root.endswith((".gov", ".mil"))
            or (
                item.position <= 2
                and item.is_homepage
                and root in _BIG_DOMAINS
                and (item.domain_age_days is None or item.domain_age_days > 365)
            )
        )
        contestable = max(0, len(top10) - locked_slots) if top10 else snapshot.contestable_slots
        return replace(
            snapshot, items=items, top_n_fetched=len(items),
            weak_domain_homepages_count=sum(age <= 365 for age in homepage_ages),
            strong_domain_homepages_count=sum(age > 365 for age in homepage_ages),
            unmet_intent_gap=sum(_has_intent_gap(item, root) for item, root in top10) >= 3,
            single_domain_plus_mega_inner=dedicated_homepages <= 1 and mega_inner_pages >= 6,
            contestable_slots=contestable,
        )

    def fetch_allintitle_count(self, keyword: str, country: str = "US", language: str = "en") -> int | None:
        if not (self.serper_api_key or self.serpapi_key or (self.dataforseo_login and self.dataforseo_password)):
            return None
        return self.search(f'allintitle:"{keyword}"', country, language, use_cache=False).allintitle_count

    def fetch_autocomplete(self, keyword: str, country: str = "US", language: str = "en") -> list[str]:
        return self._fetch_suggestions(keyword, country, language)

    def fetch_youtube_autocomplete(self, keyword: str, country: str = "US", language: str = "en") -> list[str]:
        return self._fetch_suggestions(keyword, country, language, ds="yt")

    def _fetch_suggestions(self, keyword: str, country: str, language: str, **options: str) -> list[str]:
        query = urlencode({"client": "firefox", **options, "q": keyword, "gl": country.lower(), "hl": language.lower()})
        try:
            data = self._json("https://suggestqueries.google.com/complete/search?" + query)
        except (OSError, ValueError):
            return []
        if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
            return [value for value in data[1] if isinstance(value, str)]
        return []

    def expand_autocomplete_matrix(
        self, keyword: str, site_type: str | None = None, country: str = "US",
        language: str = "en", max_queries: int = 8, include_youtube: bool = False,
    ) -> AutocompleteMatrix:
        keyword = " ".join(keyword.split())
        if not keyword or max_queries <= 0:
            return {"base": [], "modifiers": {}, "unique": []}
        modifiers = {
            "game": ("online", "free", "unblocked", "browser"),
            "tool": ("generator", "free", "online", "ai"),
            "guide": ("wiki", "codes", "guide", "tier list", "calculator"),
        }.get(site_type, ("free", "online", "guide", "alternatives"))

        def normalize(suggestions: list[str]) -> list[str]:
            values = (" ".join(value.split()).casefold() for value in suggestions)
            return sorted({value for value in values if value})

        base = normalize(self.fetch_autocomplete(keyword, country, language))
        variants = {
            modifier: normalize(self.fetch_autocomplete(f"{keyword} {modifier}", country, language))
            for modifier in modifiers[:max_queries - 1]
        }
        unique = set(base).union(*variants.values())
        matrix: AutocompleteMatrix = {"base": base, "modifiers": variants, "unique": []}
        if include_youtube:
            matrix["youtube"] = normalize(self.fetch_youtube_autocomplete(keyword, country, language))
            unique.update(matrix["youtube"])
        matrix["unique"] = sorted(unique)
        return matrix
