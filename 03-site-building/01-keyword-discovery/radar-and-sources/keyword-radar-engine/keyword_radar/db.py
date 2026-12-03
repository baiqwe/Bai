"""SQLite persistence for radar signals, reports, and collection state."""

from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sqlite3
from typing import Any

from .models import KeywordScore, RawSignal, SerpItem, SerpSnapshot, SiteType, TrendReport


def _normalize(keyword: str) -> str:
    return " ".join(keyword.lower().split())


def _now() -> str:
    return datetime.now(UTC).isoformat()


class RadarDB:
    def __init__(self, db_path: str | Path):
        if str(db_path) != ":memory:":
            db_path = Path(db_path).expanduser()
            db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS keywords (
                id INTEGER PRIMARY KEY, normalized_keyword TEXT NOT NULL UNIQUE,
                keyword TEXT NOT NULL, site_type TEXT, source TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'new', notes TEXT NOT NULL DEFAULT '',
                first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY, keyword_id INTEGER NOT NULL REFERENCES keywords(id),
                keyword TEXT NOT NULL, source TEXT NOT NULL, site_type_hint TEXT,
                source_url TEXT NOT NULL, discovered_at TEXT NOT NULL, raw_meta TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS signals_keyword_source ON signals(keyword_id, source);
            CREATE TABLE IF NOT EXISTS trends_snapshots (
                id INTEGER PRIMARY KEY, normalized_keyword TEXT NOT NULL, payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS trends_keyword ON trends_snapshots(normalized_keyword, id);
            CREATE TABLE IF NOT EXISTS serp_cache (
                normalized_keyword TEXT NOT NULL, country TEXT NOT NULL, language TEXT NOT NULL,
                fetched_at TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY (normalized_keyword, country, language)
            );
            CREATE TABLE IF NOT EXISTS scores (
                normalized_keyword TEXT PRIMARY KEY NOT NULL,
                recommended_site_type TEXT NOT NULL, total_score REAL NOT NULL, payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sitemap_seen (
                site_url TEXT NOT NULL, url TEXT NOT NULL, PRIMARY KEY (site_url, url)
            );
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, mode TEXT NOT NULL, started_at TEXT NOT NULL,
                finished_at TEXT, summary TEXT
            );
            CREATE TABLE IF NOT EXISTS domain_dr_cache (
                domain TEXT PRIMARY KEY NOT NULL,
                domain_rating REAL,
                version TEXT NOT NULL DEFAULT 'dr3',
                fetched_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS backlink_seen_domains (
                domain TEXT PRIMARY KEY NOT NULL,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                seen_count INTEGER NOT NULL DEFAULT 1
            );
        """)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self) -> None:
        self.conn.close()

    def upsert_signal(self, signal: RawSignal) -> int:
        keyword = _normalize(signal.keyword)
        if not keyword:
            raise ValueError("Signal keyword must contain text")
        discovered = signal.discovered_at or _now()
        with self.conn:
            row = self.conn.execute("""
                INSERT INTO keywords
                    (normalized_keyword, keyword, site_type, source, first_seen_at, last_seen_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(normalized_keyword) DO UPDATE SET
                    site_type = coalesce(keywords.site_type, excluded.site_type),
                    first_seen_at = min(keywords.first_seen_at, excluded.first_seen_at),
                    last_seen_at = max(keywords.last_seen_at, excluded.last_seen_at)
                RETURNING id
            """, (keyword, signal.keyword.strip(), signal.site_type_hint, signal.source,
                  discovered, discovered)).fetchone()
            keyword_id = row["id"]
            self.conn.execute("""
                INSERT INTO signals
                    (keyword_id, keyword, source, site_type_hint, source_url, discovered_at, raw_meta)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (keyword_id, signal.keyword, signal.source, signal.site_type_hint,
                  signal.source_url, discovered, json.dumps(signal.raw_meta)))
        return keyword_id

    def list_keywords(
        self, site_type: SiteType | None = None, status: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        rows = self.conn.execute("""
            SELECT * FROM keywords
            WHERE (? IS NULL OR site_type = ?) AND (? IS NULL OR status = ?)
            ORDER BY CASE WHEN status = 'new' AND EXISTS (
                SELECT 1 FROM signals
                WHERE keyword_id = keywords.id AND source IN (
                    'manual', 'pubspy_publisher_cluster', 'pubspy_watcher', 'steam_trending',
                    'github_trending', 'github_recent_ai', 'hn_show',
                    'community_reddit', 'community_pain_point'
                )
            ) THEN 0 ELSE 1 END, last_seen_at DESC, id DESC LIMIT ?
        """, (site_type, site_type, status, status, limit))
        return [dict(row) for row in rows]

    def get_signals_for_keyword(self, keyword: str) -> list[dict[str, Any]]:
        """Return stored signal rows (with parsed raw_meta) for a keyword, newest first."""
        norm = _normalize(keyword)
        rows = self.conn.execute("""
            SELECT s.id, s.keyword, s.source, s.site_type_hint, s.source_url,
                   s.discovered_at, s.raw_meta
            FROM signals s
            JOIN keywords k ON k.id = s.keyword_id
            WHERE k.normalized_keyword = ?
            ORDER BY s.id DESC
        """, (norm,))
        result: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            try:
                parsed_meta = json.loads(item.get("raw_meta") or "{}")
                item["raw_meta"] = parsed_meta if isinstance(parsed_meta, dict) else {}
            except (TypeError, ValueError):
                item["raw_meta"] = {}
            result.append(item)
        return result

    def update_keyword_status(
        self, normalized_keyword: str, status: str, site_type: SiteType | None = None,
        notes: str | None = None
    ) -> None:
        with self.conn:
            self.conn.execute("""
                UPDATE keywords SET status = ?, site_type = coalesce(?, site_type),
                    notes = coalesce(?, notes) WHERE normalized_keyword = ?
            """, (status, site_type, notes, _normalize(normalized_keyword)))

    def save_trend(self, report: TrendReport) -> None:
        with self.conn:
            self.conn.execute("INSERT INTO trends_snapshots (normalized_keyword, payload) VALUES (?, ?)",
                              (_normalize(report.keyword), json.dumps(report.to_dict())))

    def get_latest_trend(self, keyword: str) -> TrendReport | None:
        row = self.conn.execute("""
            SELECT payload FROM trends_snapshots WHERE normalized_keyword = ? ORDER BY id DESC LIMIT 1
        """, (_normalize(keyword),)).fetchone()
        return TrendReport(**json.loads(row["payload"])) if row else None

    def save_serp(self, snapshot: SerpSnapshot) -> None:
        fetched_at = datetime.fromisoformat(snapshot.fetched_at) if snapshot.fetched_at else datetime.now(UTC)
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=UTC)
        payload = snapshot.to_dict()
        payload["fetched_at"] = fetched_at.astimezone(UTC).isoformat()
        with self.conn:
            self.conn.execute("""
                INSERT INTO serp_cache VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(normalized_keyword, country, language) DO UPDATE SET
                    fetched_at = excluded.fetched_at, payload = excluded.payload
                WHERE excluded.fetched_at >= serp_cache.fetched_at
            """, (_normalize(snapshot.keyword), snapshot.country.upper(), snapshot.language.lower(),
                  payload["fetched_at"], json.dumps(payload)))

    def get_cached_serp(self, keyword: str, max_age_hours: int = 24) -> SerpSnapshot | None:
        return self._cached_serp(keyword, max_age_hours)

    def _cached_serp(
        self, keyword: str, max_age_hours: int, country: str | None = None, language: str | None = None
    ) -> SerpSnapshot | None:
        cutoff = (datetime.now(UTC) - timedelta(hours=max_age_hours)).isoformat()
        row = self.conn.execute("""
            SELECT payload FROM serp_cache WHERE normalized_keyword = ? AND fetched_at >= ?
                AND (? IS NULL OR country = ?) AND (? IS NULL OR language = ?)
            ORDER BY fetched_at DESC LIMIT 1
        """, (_normalize(keyword), cutoff, country, country, language, language)).fetchone()
        if row is None:
            return None
        payload = json.loads(row["payload"])
        payload["items"] = [SerpItem(**item) for item in payload["items"]]
        return SerpSnapshot(**payload)

    def save_score(self, score: KeywordScore) -> None:
        with self.conn:
            self.conn.execute("""
                INSERT INTO scores VALUES (?, ?, ?, ?)
                ON CONFLICT(normalized_keyword) DO UPDATE SET
                    recommended_site_type = excluded.recommended_site_type,
                    total_score = excluded.total_score, payload = excluded.payload
            """, (_normalize(score.keyword), score.recommended_site_type, score.total_score,
                  json.dumps(score.to_dict())))

    def list_top_candidates(self, site_type: SiteType | None = None, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.conn.execute("""
            SELECT scores.normalized_keyword, scores.payload, keywords.keyword, keywords.source,
                keywords.status, keywords.notes, keywords.site_type
            FROM scores LEFT JOIN keywords USING (normalized_keyword)
            WHERE (? IS NULL OR recommended_site_type = ?)
            ORDER BY total_score DESC, scores.normalized_keyword LIMIT ?
        """, (site_type, site_type, limit))
        candidates = []
        for row in rows:
            candidate = dict(row)
            score = json.loads(candidate.pop("payload"))
            candidate.update(score)
            candidate["keyword"] = row["keyword"] or score["keyword"]
            candidate["site_type"] = row["site_type"] or score["recommended_site_type"]
            candidate["score"] = score
            candidates.append(candidate)
        return candidates

    def has_sitemap_snapshots(self, site_url: str) -> bool:
        """Return whether any URLs have previously been recorded for `site_url`."""
        row = self.conn.execute(
            "SELECT 1 FROM sitemap_seen WHERE site_url = ? LIMIT 1",
            (site_url,),
        ).fetchone()
        return row is not None

    def record_sitemap_urls(self, site_url: str, urls: list[str]) -> list[str]:
        discovered = []
        with self.conn:
            for url in urls:
                row = self.conn.execute("""
                    INSERT INTO sitemap_seen VALUES (?, ?) ON CONFLICT DO NOTHING RETURNING url
                """, (site_url, url)).fetchone()
                if row is not None:
                    discovered.append(url)
        return discovered

    def start_run(self, mode: str) -> int:
        with self.conn:
            cursor = self.conn.execute("INSERT INTO runs (mode, started_at) VALUES (?, ?)", (mode, _now()))
        return cursor.lastrowid

    def finish_run(self, run_id: int, summary: dict[str, Any]) -> None:
        with self.conn:
            self.conn.execute("UPDATE runs SET finished_at = ?, summary = ? WHERE id = ?",
                              (_now(), json.dumps(summary), run_id))

    def save_cached_dr(
        self, domain: str, domain_rating: float | None, version: str = "dr3"
    ) -> None:
        norm = domain.strip().lower().removeprefix("www.")
        if not norm:
            return
        with self.conn:
            self.conn.execute("""
                INSERT INTO domain_dr_cache (domain, domain_rating, version, fetched_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(domain) DO UPDATE SET
                    domain_rating = excluded.domain_rating,
                    version = excluded.version,
                    fetched_at = excluded.fetched_at
            """, (norm, domain_rating, version, _now()))

    def get_cached_dr(
        self, domain: str, max_age_days: int = 30, version: str = "dr3"
    ) -> tuple[bool, float | None]:
        """Return (hit, domain_rating) for a cached domain DR."""
        norm = domain.strip().lower().removeprefix("www.")
        if not norm:
            return False, None
        cutoff = (datetime.now(UTC) - timedelta(days=max_age_days)).isoformat()
        row = self.conn.execute("""
            SELECT domain_rating FROM domain_dr_cache
            WHERE domain = ? AND version = ? AND fetched_at >= ?
            LIMIT 1
        """, (norm, version, cutoff)).fetchone()
        if row is None:
            return False, None
        val = row["domain_rating"]
        return True, (float(val) if val is not None else None)

    def get_seen_backlink_domains(self) -> set[str]:
        rows = self.conn.execute("SELECT domain FROM backlink_seen_domains").fetchall()
        return {str(r["domain"]) for r in rows}

    def record_backlink_domains(self, domains: list[str]) -> int:
        now = _now()
        added = 0
        with self.conn:
            for dom in domains:
                norm = dom.strip().lower().removeprefix("www.")
                if not norm:
                    continue
                cur = self.conn.execute("""
                    INSERT INTO backlink_seen_domains (domain, first_seen_at, last_seen_at, seen_count)
                    VALUES (?, ?, ?, 1)
                    ON CONFLICT(domain) DO UPDATE SET
                        last_seen_at = excluded.last_seen_at,
                        seen_count = backlink_seen_domains.seen_count + 1
                """, (norm, now, now))
                added += cur.rowcount
        return added
