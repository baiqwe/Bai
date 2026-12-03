"""Collect trending GitHub repositories and Hugging Face models."""

from datetime import UTC, datetime
from html.parser import HTMLParser
import json
import re
from urllib import request
from urllib.parse import urlencode, urlsplit

from ..models import RawSignal

_GITHUB = "https://github.com"
_HUGGINGFACE = "https://huggingface.co"
_REPOSITORY = re.compile(r"^/[\w.-]+/[\w.-]+/?$")


class _TrendingParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_heading = False
        self.repositories = []

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2"}:
            self.in_heading = True
        if tag == "a" and self.in_heading:
            href = dict(attrs).get("href") or ""
            if _REPOSITORY.fullmatch(href):
                self.repositories.append(href.strip("/"))

    def handle_endtag(self, tag):
        if tag in {"h1", "h2"}:
            self.in_heading = False


class TechFeedCollector:
    def __init__(self, timeout: int = 15, user_agent: str = "KeywordRadar/1.0"):
        self.timeout = timeout
        self.user_agent = user_agent

    def _get(self, url: str) -> bytes:
        req = request.Request(url, headers={"User-Agent": self.user_agent})
        with request.urlopen(req, timeout=self.timeout) as response:
            return response.read()

    def collect_github_trending(self, limit: int = 25) -> list[RawSignal]:
        if limit <= 0:
            return []
        repositories = []
        try:
            body = self._get(f"{_GITHUB}/trending").decode("utf-8", errors="replace")
        except OSError:
            body = ""
        if body.lstrip().startswith(("[", "{")):
            try:
                repositories = self._github_json(json.loads(body))
            except ValueError:
                pass
        else:
            parser = _TrendingParser()
            parser.feed(body)
            repositories = parser.repositories
        if not repositories:
            query = urlencode({"q": "stars:>100 pushed:>=" + datetime.now(UTC).date().isoformat(),
                               "sort": "stars", "order": "desc", "per_page": min(limit, 100)})
            repositories = self._github_json(json.loads(
                self._get(f"https://api.github.com/search/repositories?{query}")
            ))
        now = datetime.now(UTC).isoformat()
        return [
            RawSignal(repo.rsplit("/", 1)[-1], "github_trending", "tool",
                      f"{_GITHUB}/{repo}", now, {"repository": repo})
            for repo in list(dict.fromkeys(repositories))[:limit]
        ]

    @staticmethod
    def _github_json(payload) -> list[str]:
        rows = payload.get("items", []) if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            return []
        results = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            name = row.get("full_name") or row.get("repository")
            if not name and row.get("author") and row.get("name"):
                name = f"{row['author']}/{row['name']}"
            if not name:
                name = urlsplit(row.get("html_url") or row.get("url") or "").path.strip("/")
            if isinstance(name, str) and _REPOSITORY.fullmatch("/" + name):
                results.append(name.rstrip("/"))
        return results

    def collect_huggingface_trending(self, limit: int = 25) -> list[RawSignal]:
        if limit <= 0:
            return []
        query = urlencode({"sort": "trending", "limit": limit})
        models = json.loads(self._get(f"{_HUGGINGFACE}/api/models?{query}"))
        if not isinstance(models, list):
            return []
        now = datetime.now(UTC).isoformat()
        signals = []
        for model in models:
            if not isinstance(model, dict):
                continue
            model_id = model.get("id") or model.get("modelId")
            if isinstance(model_id, str) and model_id:
                signals.append(RawSignal(
                    model_id.rsplit("/", 1)[-1], "huggingface", "tool",
                    f"{_HUGGINGFACE}/{model_id}", now, model
                ))
                if len(signals) >= limit:
                    break
        return signals

    def collect_all(self, sources: list[str] | None = None) -> list[RawSignal]:
        collectors = {
            "github": self.collect_github_trending,
            "github_trending": self.collect_github_trending,
            "huggingface": self.collect_huggingface_trending,
            "huggingface_trending": self.collect_huggingface_trending,
        }
        if sources is None:
            sources = ["github", "huggingface"]
        signals = []
        for collect in dict.fromkeys(collectors[name] for name in sources if name in collectors):
            try:
                signals.extend(collect())
            except (OSError, ValueError):
                continue
        return signals
