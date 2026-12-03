"""Tests for radar persistence and mocked collector integrations."""

from datetime import UTC, date, datetime, timedelta
import gzip
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from keyword_radar.collectors import (
    ComboLoopCollector, CsvKeywordImporter, OpenSourceCollector, PubSpyWatcher, RdapClient,
    GoogleAdsApiError, GoogleAdsAuthError, GoogleAdsClient, GoogleAdsConfigError,
    GoogleAdsCustomerError,
    SerpClient, SitemapWatcher,
    TechFeedCollector, TrendsClient,
)
from keyword_radar.config import load_config, load_seeds
from keyword_radar.db import RadarDB
from keyword_radar.models import KeywordScore, RawSignal, SerpItem, SerpSnapshot, TrendReport


def response(payload):
    return BytesIO(payload if isinstance(payload, bytes) else json.dumps(payload).encode())


class ConfigTests(unittest.TestCase):
    def test_env_precedence_and_seed_loading(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"SERPER_API_KEY": "os"}, clear=True):
            env = Path(folder) / ".env"
            seeds = Path(folder) / "seeds.json"
            env.write_text("SERPER_API_KEY=file\nSERPAPI_KEY='from=file'\nRADAR_HTTP_TIMEOUT=8\n")
            seeds.write_text('{"geos": ["US"]}')
            config = load_config(env, seeds)
            self.assertEqual(
                (config.serper_api_key, config.serpapi_key, config.http_timeout, config.seeds_path),
                ("os", "from=file", 8, seeds),
            )
            self.assertEqual(load_seeds(config.seeds_path), {"geos": ["US"]})
            seeds.write_text("[]")
            with self.assertRaises(ValueError):
                load_seeds(seeds)

    def test_token_file_parsing_formats(self):
        from keyword_radar.config import _read_token_file

        with TemporaryDirectory() as folder:
            raw_tok = Path(folder) / "ads.token"
            raw_tok.write_text("1//fake-refresh-token\n", encoding="utf-8")
            self.assertEqual(_read_token_file(raw_tok)["refresh_token"], "1//fake-refresh-token")

            kv_tok = Path(folder) / "kv.token"
            kv_tok.write_text("REFRESH_TOKEN=1//kv-tok\nDEVELOPER_TOKEN=dev-123\nCUSTOMER_ID=123-456-7890\n", encoding="utf-8")
            self.assertEqual(
                _read_token_file(kv_tok),
                {"refresh_token": "1//kv-tok", "developer_token": "dev-123", "customer_id": "123-456-7890"},
            )

            json_tok = Path(folder) / "tok.json"
            json_tok.write_text(json.dumps({"refresh_token": "1//json-tok", "login_customer_id": "9998887776"}), encoding="utf-8")
            self.assertEqual(
                _read_token_file(json_tok),
                {"refresh_token": "1//json-tok", "login_customer_id": "9998887776"},
            )


class GoogleAdsTests(unittest.TestCase):
    def setUp(self):
        self.oauth_url = "https://oauth2.googleapis.com/token"
        self.ads_url = "https://googleads.googleapis.com/v26"
        self.token = token_urlsafe()
        self.client = GoogleAdsClient(
            *(token_urlsafe() for _ in range(3)), login_customer_id="(987) 654-3210",
            developer_token=token_urlsafe(), timeout=8, user_agent="TestRadar",
        )
        self.fetch = self.enterContext(patch("urllib.request.urlopen"))

    def test_from_config_oauth_web_and_env_overrides(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=True):
            oauth = Path(folder) / "oauth.json"
            env = Path(folder) / ".env"
            oauth.write_text(json.dumps({"web": {
                "client_id": self.client.client_id,
                "client_secret": self.client.client_secret,
            }}))
            settings = (
                f"GOOGLE_ADS_OAUTH_JSON={oauth}\n"
                f"GOOGLE_ADS_REFRESH_TOKEN={self.client.refresh_token}\n"
                f"GOOGLE_ADS_DEVELOPER_TOKEN={self.client.developer_token}\n"
                "GOOGLE_ADS_CUSTOMER_ID=123-456-7890\n"
                "GOOGLE_ADS_LOGIN_CUSTOMER_ID=(987) 654-3210\n"
                "RADAR_HTTP_TIMEOUT=8\nRADAR_USER_AGENT=TestRadar\n"
            )
            env.write_text(settings)
            client = GoogleAdsClient.from_config(load_config(env))
            self.assertTrue(client.is_configured())
            self.assertTrue(client.client_id == self.client.client_id)
            self.assertTrue(client.client_secret == self.client.client_secret)
            self.assertTrue(client.refresh_token == self.client.refresh_token)
            self.assertTrue(client.developer_token == self.client.developer_token)
            self.assertEqual((client.customer_id, client.login_customer_id, client.timeout, client.user_agent),
                             ("1234567890", "9876543210", 8, "TestRadar"))

            override_id, override_secret = token_urlsafe(), token_urlsafe()
            env.write_text(settings + f"GOOGLE_ADS_CLIENT_ID={override_id}\n"
                           f"GOOGLE_ADS_CLIENT_SECRET={override_secret}\n")
            client = GoogleAdsClient.from_config(load_config(env))
            self.assertTrue(client.client_id == override_id)
            self.assertTrue(client.client_secret == override_secret)

    def test_exchange_token_request_and_invalid_grant(self):
        with self.assertRaises(GoogleAdsConfigError):
            GoogleAdsClient().exchange_access_token()
        self.fetch.assert_not_called()
        echoed = " ".join((self.client.client_id, self.client.client_secret,
                           self.client.refresh_token, self.client.developer_token, self.token))
        oauth_error = {"error": "invalid_grant", "error_description": echoed}
        self.fetch.side_effect = [
            response({"access_token": self.token}),
            response(oauth_error),
            HTTPError(self.oauth_url, 400, echoed, {}, response(oauth_error)),
        ]
        self.assertTrue(self.client.exchange_access_token() == self.token)
        req = self.fetch.call_args.args[0]
        self.assertEqual((req.full_url, req.get_method()), (self.oauth_url, "POST"))
        self.assertEqual(req.get_header("Content-type"), "application/x-www-form-urlencoded")
        self.assertEqual(req.get_header("User-agent"), "TestRadar")
        self.assertEqual(self.fetch.call_args.kwargs, {"timeout": 8})
        form = parse_qs(req.data.decode())
        self.assertEqual(form.get("grant_type"), ["refresh_token"])
        self.assertTrue(form.get("client_id") == [self.client.client_id])
        self.assertTrue(form.get("client_secret") == [self.client.client_secret])
        self.assertTrue(form.get("refresh_token") == [self.client.refresh_token])
        for _ in range(2):
            with self.assertRaises(GoogleAdsAuthError) as raised:
                self.client.exchange_access_token()
            exc = raised.exception
            self.assertTrue(exc.error_code == "invalid_grant")
            self.assertTrue(str(exc) == exc.message ==
                            "OAuth refresh_token is invalid or expired (invalid_grant); please re-authorize.")
            self.assertIsNone(exc.__context__)

    def test_customer_discovery_and_selection(self):
        one = {"resourceNames": ["customers/1234567890"]}
        self.fetch.side_effect = [
            response(one), response(one),
            response({"resourceNames": ["customers/1234567890", "customers/1112223333"]}),
            response({}),
        ]
        self.assertEqual(self.client.list_accessible_customers(self.token), ["1234567890"])
        req = self.fetch.call_args.args[0]
        self.assertEqual(req.full_url, f"{self.ads_url}/customers:listAccessibleCustomers")
        self.assertEqual(req.get_method(), "GET")
        self.assertEqual(req.get_header("Login-customer-id"), "9876543210")
        self.assertEqual(self.client.resolve_customer_id(self.token), "1234567890")
        with self.assertRaisesRegex(GoogleAdsCustomerError, "please set GOOGLE_ADS_CUSTOMER_ID") as raised:
            self.client.resolve_customer_id(self.token)
        self.assertEqual(raised.exception.customers, ["1234567890", "1112223333"])
        with self.assertRaisesRegex(GoogleAdsCustomerError, "No accessible") as raised:
            self.client.resolve_customer_id(self.token)
        self.assertEqual(raised.exception.customers, [])
        self.fetch.reset_mock()
        self.assertEqual(GoogleAdsClient(customer_id="customer 123-456-7890").resolve_customer_id(),
                         "1234567890")
        self.fetch.assert_not_called()

    def test_historical_metrics_payload_and_mapping(self):
        self.client.customer_id = "1234567890"
        self.fetch.side_effect = [response({"access_token": self.token}), response({"results": [
            {"text": "Orbit Tool", "closeVariants": ["Orbit", "Orbit Tools", ""], "keywordMetrics": {
                "avgMonthlySearches": "14800", "competition": "HIGH", "competitionIndex": "0",
                "monthlySearchVolumes": [
                    {"year": "2025", "month": "JANUARY", "monthlySearches": "0"},
                    {"year": 2025, "month": "FEBRUARY"},
                    {"year": 2025, "month": "MARCH", "monthlySearches": 720},
                    {"year": 2025, "month": "APRIL", "monthlySearches": "14800"},
                ],
            }},
            {"text": "Orbit", "keywordMetrics": {"avgMonthlySearches": 720}},
            {"text": "zero", "keywordMetrics": {"avgMonthlySearches": 0}},
            {"text": "missing"},
        ]})]
        keywords = ["Orbit Tool", "orbit", " ORBIT  TOOLS ", "zero", "missing", "Unknown"]
        result = self.client.fetch_historical_metrics(keywords + ["Orbit Tool", "", "   "])
        self.assertEqual(self.fetch.call_count, 2)
        req = self.fetch.call_args.args[0]
        self.assertEqual(req.full_url, f"{self.ads_url}/customers/1234567890:generateKeywordHistoricalMetrics")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(json.loads(req.data), {
            "keywords": keywords, "geoTargetConstants": ["geoTargetConstants/2840"],
            "language": "languageConstants/1000", "keywordPlanNetwork": "GOOGLE_SEARCH",
        })
        self.assertEqual(set(dict(req.header_items())), {
            "Authorization", "Content-type", "User-agent", "Login-customer-id", "Developer-token",
        })
        self.assertTrue(req.get_header("Authorization") == f"Bearer {self.token}")
        self.assertTrue(req.get_header("Developer-token") == self.client.developer_token)
        self.assertEqual(req.get_header("Content-type"), "application/json")
        self.assertEqual(req.get_header("User-agent"), "TestRadar")
        self.assertEqual(req.get_header("Login-customer-id"), "9876543210")
        self.assertEqual(self.fetch.call_args.kwargs, {"timeout": 8})
        self.assertEqual(result["customer_id"], "1234567890")
        self.assertEqual(result["unmatched"], ["Unknown"])
        primary, exact, zero, missing = result["results"]
        self.assertEqual([row["avg_monthly_searches"] for row in result["results"]],
                         [14800, 720, 0, None])
        self.assertEqual((primary["competition"], primary["competition_index"]), ("HIGH", 0))
        self.assertIsNone(missing["competition_index"])
        self.assertEqual(primary["close_variants"], ["Orbit", "Orbit Tools"])
        self.assertEqual(primary["monthly_search_volumes"], [
            {"year": 2025, "month": "JANUARY", "monthly_searches": 0},
            {"year": 2025, "month": "FEBRUARY", "monthly_searches": None},
            {"year": 2025, "month": "MARCH", "monthly_searches": 720},
            {"year": 2025, "month": "APRIL", "monthly_searches": 14800},
        ])
        self.assertEqual(result["by_keyword"], {
            "orbit tool": primary, "orbit tools": primary, "orbit": exact,
            "zero": zero, "missing": missing,
        })
        snapshot = self.client.to_serp_snapshot("zero", zero, country="GB")
        self.assertEqual((snapshot.search_volume_us, snapshot.provider, snapshot.country),
                         (0, "google_ads", "GB"))
        trend = self.client.to_trend_report("orbit tool", primary)
        self.assertEqual((trend.series_12m, trend.provider), ([0, 720, 14800], "google_ads"))

    def test_historical_metrics_chunks_and_custom_targeting(self):
        client = GoogleAdsClient(customer_id="1234567890")
        self.fetch.side_effect = [response({}), response({})]
        keywords = [f"keyword {i}" for i in range(10_001)]
        with patch.object(client, "exchange_access_token", return_value=self.token) as exchange:
            result = client.fetch_historical_metrics(
                keywords, ["geoTargetConstants/2826"], "languageConstants/1002", "GOOGLE_SEARCH_AND_PARTNERS",
            )
        exchange.assert_called_once()
        requests = [record.args[0] for record in self.fetch.call_args_list]
        self.assertEqual([len(json.loads(req.data)["keywords"]) for req in requests], [10_000, 1])
        for req, chunk in zip(requests, (keywords[:-1], keywords[-1:]), strict=True):
            self.assertEqual(json.loads(req.data), {
                "keywords": chunk, "geoTargetConstants": ["geoTargetConstants/2826"],
                "language": "languageConstants/1002", "keywordPlanNetwork": "GOOGLE_SEARCH_AND_PARTNERS",
            })
            self.assertIsNone(req.get_header("Login-customer-id"))
            self.assertFalse(req.has_header("Developer-token"))
        self.assertEqual(result["unmatched"], keywords)

    def test_historical_metrics_403_and_redacted_details(self):
        self.client.customer_id = "1234567890"
        self.fetch.side_effect = [response({"access_token": self.token}), HTTPError(
            self.ads_url, 403, "Forbidden", {}, response({"error": {
                "status": "PERMISSION_DENIED",
                "message": f"Permission denied for {self.token} and {self.client.developer_token}.",
                "details": [{}, {"errors": [{"errorCode": {"authorizationError": "USER_PERMISSION_DENIED"}}]}],
            }}),
        )]
        with self.assertRaises(GoogleAdsApiError) as raised:
            self.client.fetch_historical_metrics(["orbit"])
        exc = raised.exception
        self.assertEqual(exc.status_code, 403)
        self.assertTrue((exc.error_code, exc.error_status) == ("USER_PERMISSION_DENIED", "PERMISSION_DENIED"))
        self.assertTrue(exc.detail == "Permission denied for [redacted] and [redacted].")
        self.assertTrue(str(exc) == "Google Ads HTTP 403 (USER_PERMISSION_DENIED): " + exc.detail)
        self.assertIsNone(exc.__context__)

    def test_verify_readonly_uses_default_keywords(self):
        with patch.object(self.client, "fetch_historical_metrics", return_value={
            "customer_id": "1234567890", "results": [{"text": "string art generator"}],
        }) as fetch_metrics:
            self.assertEqual(self.client.verify_readonly(), {
                "ok": True, "customer_id": "1234567890", "results": [{"text": "string art generator"}],
            })
        fetch_metrics.assert_called_once_with(["fers annuity calculator", "string art generator"])


class DBTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "data" / "radar.sqlite3"
        self.db = self.enterContext(RadarDB(self.path))

    def test_signals_and_keyword_status(self):
        first = RawSignal("  Sky\t Runner  ", "manual", raw_meta={"name": "seed"})
        first_id = self.db.upsert_signal(first)
        self.assertEqual(self.db.upsert_signal(RawSignal("SKY RUNNER", "feed", "game")), first_id)
        self.assertEqual(self.db.conn.execute("SELECT count(*) FROM signals").fetchone()[0], 2)
        row = self.db.list_keywords("game", "new", limit=1)[0]
        self.assertEqual(row["normalized_keyword"], "sky runner")
        self.db.update_keyword_status("Sky Runner", "shortlisted", "guide", "tested")
        self.db.update_keyword_status("sky runner", "analyzed")
        self.assertEqual(self.db.list_keywords("game"), [])
        self.assertEqual(self.db.list_keywords(status="new"), [])
        row = self.db.list_keywords("guide", "analyzed")[0]
        self.assertEqual(row["notes"], "tested")
        with self.assertRaises(TypeError):
            self.db.upsert_signal(RawSignal("rollback", "manual", raw_meta={"bad": object()}))
        self.assertEqual(len(self.db.list_keywords()), 1)

    def test_trends_and_cache_expiry(self):
        self.assertIsNone(self.db.get_latest_trend("orbit"))
        self.db.save_trend(TrendReport("Orbit", series_7d=[1]))
        latest = TrendReport("orbit", series_7d=[2, 5], provider="serpapi")
        self.db.save_trend(latest)
        self.assertEqual(self.db.get_latest_trend(" ORBIT "), latest)

        self.assertIsNone(self.db.get_cached_serp("orbit"))
        old = (datetime.now(UTC) - timedelta(hours=25)).isoformat()
        self.db.save_serp(SerpSnapshot("orbit", fetched_at=old))
        self.assertIsNone(self.db.get_cached_serp("orbit"))
        self.assertIsNotNone(self.db.get_cached_serp("orbit", max_age_hours=26))
        item = SerpItem(1, "Orbit game", "https://example.com/", "example.com", is_homepage=True)
        self.db.save_serp(SerpSnapshot("Orbit", items=[item], provider="serper"))
        self.db.save_serp(SerpSnapshot("orbit", fetched_at=old))
        self.assertEqual(self.db.get_cached_serp(" ORBIT ").items, [item])

    def test_scores_and_ranking(self):
        self.db.upsert_signal(RawSignal("Orbit", "manual", "game"))
        higher = KeywordScore("orbit", "game", "new", 85, 80, 90, 70, "go_new_site")
        lower = KeywordScore("Agent", "tool", "evergreen", 60, 60, 60, 60, "watch")
        self.db.save_score(lower)
        self.db.save_score(higher)
        self.assertEqual(self.db.list_top_candidates(limit=1)[0]["score"], higher.to_dict())
        self.assertEqual(self.db.list_top_candidates("tool")[0]["total_score"], 60)
        self.assertEqual(self.db.list_top_candidates("guide"), [])
        lower.total_score = 90
        self.db.save_score(lower)
        self.assertEqual([row["keyword"] for row in self.db.list_top_candidates()], ["Agent", "Orbit"])

    def test_sitemap_seen_and_runs_persist(self):
        self.assertEqual(self.db.record_sitemap_urls("first", ["a", "a", "b"]), ["a", "b"])
        self.assertEqual(self.db.record_sitemap_urls("first", ["b", "a", "c"]), ["c"])
        self.assertEqual(self.db.record_sitemap_urls("second", ["a"]), ["a"])
        run_id = self.db.start_run("collect")
        self.db.finish_run(run_id, {"count": 3})
        with RadarDB(self.path) as other:
            self.assertEqual(other.record_sitemap_urls("first", ["a", "c"]), [])
            run = other.conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            self.assertEqual((run["mode"], json.loads(run["summary"])), ("collect", {"count": 3}))
            self.assertLessEqual(run["started_at"], run["finished_at"])
        with self.assertRaises(sqlite3.ProgrammingError):
            other.list_keywords()

    def test_explicit_close(self):
        db = RadarDB(":memory:")
        db.close()
        with self.assertRaises(sqlite3.ProgrammingError):
            db.list_keywords()

    def test_new_keywords_prioritize_strong_signals(self):
        preferred = (
            "manual", "pubspy_publisher_cluster", "pubspy_watcher", "steam_trending",
            "github_trending", "github_recent_ai", "hn_show",
        )
        for source in preferred:
            self.db.upsert_signal(RawSignal(source, source, "tool", discovered_at="2026-01-01"))
        self.db.upsert_signal(RawSignal("Bulk", "trends_rss", "tool", discovered_at="2026-11-01"))
        self.db.upsert_signal(RawSignal("Shared", "sitemap_watcher", "tool", discovered_at="2026-10-01"))
        self.db.upsert_signal(RawSignal("Shared", "hn_show", "tool", discovered_at="2026-01-01"))
        keywords = [row["keyword"] for row in self.db.list_keywords("tool", "new", limit=8)]
        self.assertEqual(keywords[0], "Shared")
        self.assertEqual(set(keywords[1:]), set(preferred))


class SitemapTests(unittest.TestCase):
    def test_url_keyword_filters(self):
        for path in (
            "/author/editor", "/page/2/", "/zh", "/en/", "/legal/privacy-policy.html",
            "/contact", "/terms-of-service", "/devlog/update", "/chess-videos/match",
            "/tags/arcade", "/categories/action", "/posts/123", "/a",
            "/posts/one-two-three-four-five-six-seven-eight",
        ):
            with self.subTest(path=path):
                self.assertEqual(SitemapWatcher.url_to_keyword("https://example.com" + path), "")
        self.assertEqual(SitemapWatcher.url_to_keyword("https://example.com/games/neon-drift"), "neon drift")
        self.assertEqual(SitemapWatcher.url_to_keyword("https://example.com/posts/alpha-wave.html"), "alpha wave")

    @patch("urllib.request.urlopen")
    def test_index_visits_content_and_recent_children_first(self, fetch):
        index = b"""<sitemapindex>
            <sitemap><loc>older.xml</loc><lastmod>2026-01-01</lastmod></sitemap>
            <sitemap><loc>recent.xml</loc><lastmod>2026-11-01</lastmod></sitemap>
            <sitemap><loc>games.xml</loc></sitemap>
            <sitemap><loc>games-zh.xml</loc><lastmod>2026-11-20</lastmod></sitemap>
            <sitemap><loc>author.xml</loc></sitemap>
        </sitemapindex>"""
        def fake_open(req, timeout):
            path = urlsplit(req.full_url).path
            if path == "/sitemap.xml":
                return response(index)
            return response(f"<urlset><url><loc>{path[:-4]}</loc></url></urlset>".encode())

        fetch.side_effect = fake_open
        url = "https://example.com/sitemap.xml"
        self.assertEqual(SitemapWatcher().fetch_sitemap_urls(url, 4), [
            "https://example.com/games", "https://example.com/recent", "https://example.com/older",
        ])

    @patch("urllib.request.urlopen")
    def test_nested_index_gzip_invalid_xml_and_diff(self, fetch):
        site_url = "https://example.com/sitemap.xml"
        index = b"""<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
            <sitemap><loc>broken.xml</loc></sitemap>
            <sitemap><loc>games.xml.gz</loc></sitemap>
            <sitemap><loc>sitemap.xml</loc></sitemap>
        </sitemapindex>"""
        first = "<url><loc>https://example.com/games/Sky%20Runner.html</loc></url>"
        second = "<url><loc>https://example.com/game/night-rider/</loc></url>"
        files = {"/sitemap.xml": index, "/broken.xml": b"<invalid"}

        def mock_open(req, timeout):
            return response(files[urlsplit(req.full_url).path])

        fetch.side_effect = mock_open
        files["/games.xml.gz"] = gzip.compress(f"<urlset>{first}{first}</urlset>".encode())
        watcher = SitemapWatcher()
        site = {"url": site_url, "site_type": "game", "name": "Example", "max_urls": 2}
        with RadarDB(":memory:") as db:
            signals = watcher.collect([site], db)
            self.assertEqual([(s.keyword, s.site_type_hint) for s in signals], [("sky runner", "game")])
            self.assertEqual(signals[0].raw_meta["site_name"], "Example")
            self.assertEqual(watcher.collect([site], db), [])
            files["/games.xml.gz"] = gzip.compress(f"<urlset>{first}{second}</urlset>".encode())
            self.assertEqual([s.keyword for s in watcher.collect([site], db)], ["night rider"])
            self.assertEqual(len(watcher.fetch_sitemap_urls(site_url, max_urls=1)), 1)
        self.assertEqual(watcher.url_to_keyword("https://example.com/tools/"), "")


class TechFeedTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_github_html_and_huggingface(self, fetch):
        fetch.side_effect = [
            response(b'<article><h2><a href="/owner/Orbit">owner / Orbit</a></h2></article>'),
            response([{"id": "org/Star-Model"}]),
        ]
        signals = TechFeedCollector().collect_all()
        self.assertEqual([(s.keyword, s.source) for s in signals], [
            ("Orbit", "github_trending"), ("Star-Model", "huggingface")
        ])
        self.assertIn("sort=trending", fetch.call_args.args[0].full_url)

    @patch("urllib.request.urlopen")
    def test_github_fallback_and_source_isolation(self, fetch):
        collector = TechFeedCollector()
        fetch.side_effect = [response(b"<html></html>"), response({"items": [{"full_name": "org/fallback"}]})]
        self.assertEqual(collector.collect_github_trending(limit=1)[0].keyword, "fallback")
        fetch.side_effect = [URLError("offline"), URLError("offline"), response([{"modelId": "org/model"}])]
        self.assertEqual([s.keyword for s in collector.collect_all()], ["model"])
        self.assertEqual(collector.collect_all([]), [])


class RdapTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_registration_date_and_root_cache(self, fetch):
        fetch.return_value = response({"events": [
            {"eventAction": "last changed", "eventDate": "2023-01-01"},
            {"eventAction": "registration", "eventDate": "invalid"},
            {"eventAction": "registered", "eventDate": "2024-01-02T12:30:00Z"},
        ]})
        client = RdapClient(timeout=4, user_agent="TestRadar")
        result = client.lookup_domain_age("https://Shop.Example.CO.UK.:443/play", date(2024, 1, 12))
        self.assertEqual(result, {
            "domain": "example.co.uk", "registered": True, "registration_date": "2024-01-02",
            "domain_age_days": 10, "error": "",
        })
        self.assertEqual(client.lookup_domain_age("example.co.uk", date(2020, 1, 1))["domain_age_days"], 0)
        fetch.assert_called_once()
        self.assertEqual(fetch.call_args.args[0].full_url, "https://rdap.org/domain/example.co.uk")
        self.assertEqual(fetch.call_args.args[0].get_header("User-agent"), "TestRadar")
        self.assertEqual(fetch.call_args.kwargs, {"timeout": 4})

    @patch("urllib.request.urlopen")
    def test_unregistered_unknown_and_missing_date(self, fetch):
        url = "https://rdap.org/domain/example.com"
        # .com domains try direct registry RDAP first, then fall back to rdap.org on non-404 errors
        fetch.side_effect = [
            HTTPError(url, 404, "Missing", {}, None),
            TimeoutError(), TimeoutError(),
            HTTPError(url, 429, "Rate limited", {}, None), HTTPError(url, 429, "Rate limited", {}, None),
            URLError("offline"), URLError("offline"),
            response(b"invalid JSON"), response(b"invalid JSON"),
            response({"events": []}),
        ]
        client = RdapClient()
        self.assertEqual(client.lookup_domain_age("example.com"), {
            "domain": "example.com", "registered": False, "registration_date": "",
            "domain_age_days": None, "error": "",
        })
        for domain in ("timeout.com", "limited.com", "offline.com", "malformed.com"):
            with self.subTest(domain=domain):
                result = client.lookup_domain_age(domain)
                self.assertIsNone(result["registered"])
                self.assertIsNone(result["domain_age_days"])
                self.assertEqual(result["registration_date"], "")
                self.assertTrue(result["error"])
        result = client.lookup_domain_age("undated.com")
        self.assertIs(result["registered"], True)
        self.assertIsNone(result["domain_age_days"])

    @patch("urllib.request.urlopen")
    def test_saturation_excludes_unknown_and_deduplicates_roots(self, fetch):
        def fetch_domain(req, timeout):
            if req.full_url.endswith("orbit.com"):
                return response({"events": [{"eventAction": "registration", "eventDate": "2020-01-01"}]})
            if req.full_url.endswith("orbit.io"):
                raise URLError("offline")
            raise HTTPError(req.full_url, 404, "Missing", {}, None)

        fetch.side_effect = fetch_domain
        client = RdapClient()
        self.assertEqual(client.check_domain_saturation(
            ["orbit.com", "www.orbit.com", "orbit.io", "orbit-tool.org", "oribt.net"], max_workers=3,
        ), {
            "checked": 3, "taken": 1, "available": 2, "saturation_ratio": 0.333,
            "taken_domains": ["orbit.com"], "available_domains": ["orbit-tool.org", "oribt.net"],
        })
        # 1 for orbit.com + 2 for orbit.io (registry + rdap.org fallback) + 1 for orbit-tool.org + 1 for oribt.net
        self.assertEqual(fetch.call_count, 5)
        self.assertIsNone(client.check_domain_saturation(["orbit.io"])["saturation_ratio"])
        self.assertEqual(fetch.call_count, 5)


class TrendsTests(unittest.TestCase):
    def test_analyze_short_windows(self):
        analyze = TrendsClient.analyze_short_windows
        self.assertEqual(analyze([0, 1, 2], [8, 4, 0]), {
            "slope_24h": 1.0, "slope_4h": -4.0, "short_window_hot": True,
        })
        self.assertTrue(analyze([20, 15, 15, 15], [])["short_window_hot"])
        self.assertTrue(analyze([], [20, 15, 15])["short_window_hot"])
        self.assertFalse(analyze([20, 14, 15, 15], [20, 14, 15])["short_window_hot"])
        self.assertEqual(analyze([], [0]), {
            "slope_24h": 0.0, "slope_4h": 0.0, "short_window_hot": False,
        })

    @patch.object(TrendsClient, "_fetch")
    def test_inspect_keyword_with_short_windows(self, fetch):
        def timeline(*values):
            return {"interest_over_time": {"timeline_data": [
                {"values": [{"extracted_value": value}]} for value in values
            ]}}

        self.assertIsNone(TrendsClient().inspect_keyword("orbit", include_short_windows=True).slope_24h)
        fetch.assert_not_called()
        fetch.side_effect = [timeline(0, 20), timeline(10, 20), timeline(24, 12, 0), timeline(0, 10)]
        report = TrendsClient("key").inspect_keyword("orbit", include_short_windows=True)
        self.assertEqual((report.slope_24h, report.slope_4h, report.short_window_hot), (-12.0, 10.0, True))
        self.assertEqual(fetch.call_args_list, [
            call("orbit", "today 12-m", "TIMESERIES"),
            call("orbit,gpts", "now 7-d", "TIMESERIES"),
            call("orbit", "now 1-d", "TIMESERIES"),
            call("orbit", "now 4-H", "TIMESERIES"),
        ])

    def test_detect_seasonal_trap(self):
        for series, expected in [
            ([12] * 6 + [25, 60], True),
            ([0] * 10 + [70, 100], True),
            ([0] * 5 + [60], True),
            ([0] * 4 + [60], False),
            ([0] * 5 + [90, 80], False),
            ([15] * 7 + [60], False),
            ([0] * 7 + [59], False),
        ]:
            with self.subTest(series=series):
                self.assertEqual(TrendsClient.detect_seasonal_trap(series), expected)

    @patch("urllib.request.urlopen")
    def test_scan_roots_rising(self, fetch):
        self.assertEqual(TrendsClient().scan_roots_rising(["pdf"]), [])
        self.assertEqual(TrendsClient("key").scan_roots_rising(["pdf"], limit_per_root=0), [])
        fetch.assert_not_called()
        fetch.side_effect = [
            URLError("offline"),
            response({"error": "rate limited"}),
            response({"related_queries": None}),
            response({"related_queries": {"rising": [
                {}, {"query": " pdf converter ", "value": "Breakout"}, {"query": "pdf editor", "value": "+500%"},
            ]}}),
            response({"related_queries": {"rising": [{"query": "image crop", "value": "+150%"}]}}),
        ]
        roots = ["offline", "limited", "empty", "pdf", "image"]
        signals = TrendsClient("key").scan_roots_rising(roots, geo="GB", limit_per_root=1)
        self.assertEqual([signal.keyword for signal in signals], ["pdf converter", "image crop"])
        first = signals[0]
        self.assertEqual((first.source, first.site_type_hint), ("trends_roots_rising", "tool"))
        self.assertEqual(first.raw_meta, {"root": "pdf", "rise_value": "Breakout"})
        self.assertTrue(first.discovered_at)
        self.assertEqual(urlsplit(first.source_url).hostname, "trends.google.com")
        for root, request_call in zip(roots, fetch.call_args_list, strict=True):
            self.assertEqual(parse_qs(urlsplit(request_call.args[0]).query), {
                "q": [root], "engine": ["google_trends"], "api_key": ["key"], "date": ["today 3-m"],
                "data_type": ["RELATED_QUERIES"], "geo": ["GB"],
            })

    def test_series_math(self):
        client = TrendsClient()
        fresh = client.analyze_series([0] * 8 + [20, 30], [10, 20, 30], [10, 10, 10])
        self.assertEqual(fresh, {
            "recent_7d_slope": 10.0, "is_new_term": True, "is_resurgent": False,
            "ratio_vs_gpts": 2.0, "estimated_daily_searches": 10000,
        })
        resurgent = client.analyze_series([12, 65, 50, 8, 4, 3, 5, 10, 40, 55], [9, 6, 3])
        self.assertTrue(resurgent["is_resurgent"])
        self.assertFalse(resurgent["is_new_term"])
        self.assertEqual(resurgent["recent_7d_slope"], -3)
        brief_earlier_peak = client.analyze_series([70] + [0] * 39 + [50] * 10, [10, 20])
        self.assertTrue(brief_earlier_peak["is_resurgent"])
        self.assertFalse(brief_earlier_peak["is_new_term"])
        flat = client.analyze_series([35] * 12, [35, 35], [0, 0])
        self.assertFalse(flat["is_resurgent"])
        self.assertFalse(flat["is_new_term"])
        self.assertIsNone(flat["ratio_vs_gpts"])
        self.assertEqual(client.analyze_series([], [])["recent_7d_slope"], 0)

    @patch("urllib.request.urlopen")
    def test_rss_and_inspect(self, fetch):
        fetch.return_value = response(b"""<rss xmlns:ht="urn:trends"><channel><item>
            <title>Sky Runner</title><link>https://example.com/news</link>
            <ht:approx_traffic>200+</ht:approx_traffic></item></channel></rss>""")
        signals = TrendsClient().fetch_rss_trending("GB")
        self.assertEqual((signals[0].keyword, signals[0].raw_meta["approx_traffic"]), ("Sky Runner", "200+"))
        self.assertIn("geo=GB", fetch.call_args.args[0].full_url)
        self.assertEqual(TrendsClient().inspect_keyword("orbit").provider, "unconfigured")

        def timeline(*rows):
            return {"interest_over_time": {"timeline_data": [
                {"values": [{"extracted_value": value} for value in row]} for row in rows
            ]}}

        fetch.side_effect = [response(timeline((0,), (0,), (30,))), response(timeline((10, 5), (20, 10)))]
        report = TrendsClient("key").inspect_keyword("sky runner")
        self.assertEqual((report.provider, report.series_12m, report.series_7d),
                         ("serpapi", [0, 0, 30], [10, 20]))
        self.assertEqual(report.estimated_daily_searches, 10000)
        query = parse_qs(urlsplit(fetch.call_args.args[0]).query)
        self.assertEqual(query["q"], ["sky runner,gpts"])
        self.assertEqual(query["date"], ["now 7-d"])

    def test_analyze_90d_series_lifecycle_and_stage(self):
        client = TrendsClient()
        dates = [f"2026-11-{d:02d}" for d in range(1, 21)]
        # First seen 11-12, breakout 11-14, started from 0 in last 7d -> rising
        rising_series = [0] * 11 + [5, 12, 45, 70, 82, 90, 95, 100, 100]
        rising = client.analyze_90d_series(rising_series, dates_90d=dates, reference_date="2026-11-20")
        self.assertEqual(rising["first_seen_date"], "2026-11-12")
        self.assertEqual(rising["age_days"], 8)
        self.assertEqual(rising["breakout_date"], "2026-11-14")
        self.assertEqual(rising["trend_stage"], "rising")
        self.assertTrue(rising["sparkline"])

        # Earlier surge then cooled down -> declining with pct_change_7d
        declining_series = [0] * 4 + [20, 60, 100, 95, 85, 70, 55, 45, 35, 30, 28, 25, 22, 20, 18, 15]
        declining = client.analyze_90d_series(declining_series, dates_90d=dates, reference_date="2026-11-20")
        self.assertEqual(declining["trend_stage"], "declining")
        self.assertIsNotNone(declining["pct_change_7d"])
        self.assertLess(declining["pct_change_7d"], 0)

        # Started from zero in latest 7d window
        from_zero = [0] * 13 + [10, 25, 40, 60, 80, 95, 100]
        fz = client.analyze_90d_series(from_zero, dates_90d=dates, reference_date="2026-11-20")
        self.assertTrue(fz["started_from_zero_7d"])
        self.assertIsNone(fz["pct_change_7d"])
        self.assertEqual(fz["trend_stage"], "rising")


class SerpTests(unittest.TestCase):
    @patch("keyword_radar.collectors.serp_client.RdapClient")
    @patch("urllib.request.urlopen")
    def test_top_20_board_and_cached_enrichment(self, fetch, rdap):
        links = [
            "https://orbit-example.com/", "https://reddit.com/r/orbit",
            "https://m.youtube.com/watch?v=orbit", "https://nasa.gov/orbit",
            "https://en.wikipedia.org/wiki/Orbit", "https://github.com/project/orbit",
            "https://www.ign.com/orbit", "https://steamcommunity.steampowered.com/orbit",
            "https://other-example.com/", "https://docs.google.com/",
            "https://play.orbit-example.com/", "https://unknown-example.com/",
            "https://other-example.com/inner",
        ] + [f"https://filler.test/{index}" for index in range(7)] + ["https://outside.test/"]
        fetch.side_effect = lambda req, timeout: response({"organic": [{"link": link} for link in links]})
        ages = {"orbit-example.com": 365, "other-example.com": 366, "unknown-example.com": None}
        rdap.return_value.lookup_domain_age.side_effect = lambda root: {"domain_age_days": ages.get(root)}
        with RadarDB(":memory:") as db:
            client = SerpClient("key", db=db, timeout=12)
            snapshot = client.search("orbit")
            self.assertEqual(json.loads(fetch.call_args.args[0].data)["num"], 20)
            self.assertEqual(snapshot.top_n_fetched, 20)
            self.assertTrue(snapshot.unmet_intent_gap)
            self.assertTrue(snapshot.single_domain_plus_mega_inner)
            rdap.assert_not_called()

            enriched = client.search("orbit", enrich_domain_age=True)
            fetch.assert_called_once()
            rdap.assert_called_once_with(timeout=6)
            self.assertEqual(rdap.return_value.lookup_domain_age.call_args_list, [
                call("orbit-example.com"), call("nasa.gov"), call("other-example.com"), call("unknown-example.com"),
            ])
            self.assertEqual((enriched.weak_domain_homepages_count, enriched.strong_domain_homepages_count), (2, 1))
            self.assertEqual([enriched.items[i].domain_age_days for i in (0, 8, 9, 10, 11, 12)],
                             [365, 366, None, 365, None, 366])
            self.assertEqual(client.search("orbit"), enriched)
            shallow = client.search("orbit", num_results=3)
            self.assertEqual((shallow.top_n_fetched, shallow.weak_domain_homepages_count), (3, 1))
            self.assertFalse(shallow.unmet_intent_gap)
            self.assertFalse(shallow.single_domain_plus_mega_inner)
            self.assertEqual(client.search("orbit").top_n_fetched, 20)
            fetch.assert_called_once()

    @patch("urllib.request.urlopen")
    def test_board_thresholds_for_dedicated_homepages_and_forum_intent(self, fetch):
        links = [
            "https://reddit.com/r/orbit", "https://youtube.com/watch?v=orbit",
            "https://unknown.test/forums/orbit", "https://github.com/org/orbit",
            "https://en.wikipedia.org/wiki/Orbit", "https://ign.com/orbit",
            "https://amazon.com/orbit", "https://orbit-game.com", "https://orbit-tool.com",
        ]
        rows = [{"link": link} for link in links]
        fetch.side_effect = [response({"organic": rows}), response({"organic": [
            {**row, "title": "Orbit game guide"} if index == 2 else row
            for index, row in enumerate(rows)
        ]})]
        client = SerpClient("key")
        first = client.search("orbit")
        self.assertTrue(first.unmet_intent_gap)
        self.assertFalse(first.single_domain_plus_mega_inner)
        self.assertFalse(client.search("orbit").unmet_intent_gap)

    @patch("urllib.request.urlopen")
    def test_youtube_autocomplete(self, fetch):
        client = SerpClient()
        fetch.return_value = response(["orbit tool", ["orbit tutorial", None]])
        self.assertEqual(client.fetch_youtube_autocomplete("orbit tool", "GB", "EN"), ["orbit tutorial"])
        url = urlsplit(fetch.call_args.args[0].full_url)
        self.assertEqual((url.hostname, url.path), ("suggestqueries.google.com", "/complete/search"))
        self.assertEqual(parse_qs(url.query), {
            "client": ["firefox"], "ds": ["yt"], "q": ["orbit tool"], "gl": ["gb"], "hl": ["en"],
        })
        for result in (response({"bad": "shape"}), response(b"invalid JSON"), URLError("offline")):
            fetch.side_effect = [result]
            self.assertEqual(client.fetch_youtube_autocomplete("orbit"), [])

    @patch.object(SerpClient, "fetch_autocomplete", return_value=["orbit tool"])
    @patch.object(SerpClient, "fetch_youtube_autocomplete", return_value=[" Orbit Tool ", "orbit  tutorial"])
    def test_autocomplete_matrix_with_youtube(self, youtube, google):
        matrix = SerpClient().expand_autocomplete_matrix("orbit", max_queries=1, include_youtube=True)
        self.assertEqual(matrix, {
            "base": ["orbit tool"], "modifiers": {}, "youtube": ["orbit tool", "orbit tutorial"],
            "unique": ["orbit tool", "orbit tutorial"],
        })
        youtube.assert_called_once_with("orbit", "US", "en")
        google.assert_called_once_with("orbit", "US", "en")

    @patch("urllib.request.urlopen")
    def test_fetch_allintitle_count(self, fetch):
        for client in (SerpClient(), SerpClient(dataforseo_login="user")):
            self.assertIsNone(client.fetch_allintitle_count("orbit tool"))
        fetch.assert_not_called()
        for client, payload, expected in [
            (SerpClient(serper_api_key="key"), {"searchInformation": {"totalResults": "1,234"}}, 1234),
            (SerpClient(serper_api_key="key"), {"searchParameters": {"count": 0}}, 0),
            (SerpClient(serper_api_key="key"), {"organic": []}, None),
            (SerpClient(serpapi_key="key"), {"search_information": {"total_results": 12}}, 12),
            (SerpClient(dataforseo_login="user", dataforseo_password="pass"), {
                "tasks": [{"status_code": 20000, "result": [{"se_results_count": 34}]}],
            }, 34),
        ]:
            with self.subTest(payload=payload):
                fetch.return_value = response(payload)
                self.assertEqual(client.fetch_allintitle_count("orbit tool"), expected)
                req = fetch.call_args.args[0]
                if client.serper_api_key:
                    query = json.loads(req.data)["q"]
                elif client.serpapi_key:
                    query = parse_qs(urlsplit(req.full_url).query)["q"][0]
                else:
                    query = json.loads(req.data)[0]["keyword"]
                self.assertEqual(query, 'allintitle:"orbit tool"')

    @patch("urllib.request.urlopen")
    def test_provider_answer_boxes(self, fetch):
        for client, names in [
            (SerpClient(serper_api_key="key"), ("answerBox", "knowledgeGraph", "sportsResults")),
            (SerpClient(serpapi_key="key"), ("answer_box", "knowledge_graph", "sports_results")),
        ]:
            for name in names:
                with self.subTest(name=name):
                    fetch.return_value = response({name: {"title": "Orbit"}})
                    self.assertTrue(client.search("orbit").has_answer_box)
            fetch.return_value = response(dict.fromkeys(names, {}))
            self.assertFalse(client.search("orbit").has_answer_box)
        client = SerpClient(dataforseo_login="user", dataforseo_password="pass")
        for name in ("answer_box", "knowledge_graph", "weather", "calculator", "organic"):
            with self.subTest(name=name):
                fetch.return_value = response({"tasks": [{"status_code": 20000, "result": [{"items": [
                    {"type": name, "url": "https://example.com"},
                ]}]}]})
                snapshot = client.search("orbit", allintitle_count=0)
                self.assertEqual(snapshot.has_answer_box, name != "organic")
                self.assertEqual(snapshot.allintitle_count, 0)

    @patch.object(SerpClient, "fetch_autocomplete")
    def test_autocomplete_matrix(self, fetch):
        fetch.side_effect = [["Orbit Guide", " orbit  guide ", ""], ["orbit wiki"], ["orbit wiki", "orbit codes"]]
        matrix = SerpClient().expand_autocomplete_matrix("orbit", "guide", "GB", "en", max_queries=3)
        self.assertEqual(fetch.call_args_list, [
            call("orbit", "GB", "en"), call("orbit wiki", "GB", "en"), call("orbit codes", "GB", "en"),
        ])
        self.assertEqual(matrix, {
            "base": ["orbit guide"], "modifiers": {"wiki": ["orbit wiki"], "codes": ["orbit codes", "orbit wiki"]},
            "unique": ["orbit codes", "orbit guide", "orbit wiki"],
        })

    @patch("urllib.request.urlopen")
    def test_serper_cache_locale_and_intent(self, fetch):
        payload = {"organic": [
            {"link": "https://www.poki.com/?ref=home", "title": "Arcade", "position": 1},
            {"link": "https://site.test/tools/convert", "title": "PDF Converter"},
            {"link": "https://site.test/wiki/read", "title": "Walkthrough"},
            {"link": "https://apps.apple.com/example", "title": "Orbit"},
            {"link": "https://www.youtube.com/watch?v=abc", "title": "Orbit"},
            {"link": "https://site.test/about", "title": "Orbit"},
        ], "relatedSearches": [{"query": "orbit free"}], "peopleAlsoAsk": [{"question": "What is it?"}]}
        fetch.side_effect = lambda req, timeout: response(payload)
        with RadarDB(":memory:") as db:
            client = SerpClient("key", db=db)
            snapshot = client.search("Orbit")
            self.assertEqual(fetch.call_args.args[0].get_method(), "POST")
            self.assertEqual(snapshot.related_searches, ["orbit free"])
            self.assertEqual(snapshot.people_also_ask, ["What is it?"])
            self.assertTrue(snapshot.items[0].is_homepage)
            self.assertEqual(snapshot.items[0].domain, "poki.com")
            self.assertFalse(snapshot.items[1].is_homepage)
            self.assertEqual([item.detected_intent for item in snapshot.items], [
                "playable_game", "online_tool", "guide_wiki", "download_or_app", "video", "unknown"
            ])
            self.assertEqual(client.search(" orbit "), snapshot)
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(client.search("Orbit", country="GB").country, "GB")
            self.assertEqual(client.search("Orbit"), snapshot)
            self.assertEqual(fetch.call_count, 2)
            client.search("Orbit", use_cache=False)
            self.assertEqual(fetch.call_count, 3)

    @patch("urllib.request.urlopen")
    def test_other_providers_and_autocomplete(self, fetch):
        self.assertEqual(SerpClient().search("orbit", "FR", "fr").provider, "unconfigured")
        fetch.assert_not_called()
        fetch.return_value = response({"organic_results": [{"link": "https://test.com", "title": "Test"}]})
        serpapi = SerpClient(serpapi_key="key").search("orbit")
        self.assertEqual((serpapi.provider, serpapi.items[0].position), ("serpapi", 1))
        self.assertEqual(parse_qs(urlsplit(fetch.call_args.args[0].full_url).query)["num"], ["20"])

        fetch.return_value = response({"tasks": [{"status_code": 20000, "result": [{"items": [
            {"type": "organic", "url": "https://test.com/calculator", "rank_group": 1},
            {"type": "related_searches", "items": ["orbit calculator"]},
            {"type": "people_also_ask", "items": [{"title": "How big?"}]},
        ]}]}]})
        snapshot = SerpClient(dataforseo_login="user", dataforseo_password="pass").search("orbit")
        self.assertEqual(snapshot.provider, "dataforseo")
        self.assertEqual(snapshot.items[0].detected_intent, "online_tool")
        self.assertEqual(snapshot.related_searches, ["orbit calculator"])
        self.assertEqual(snapshot.people_also_ask, ["How big?"])
        self.assertEqual(json.loads(fetch.call_args.args[0].data)[0]["location_code"], 2840)
        self.assertEqual(json.loads(fetch.call_args.args[0].data)[0]["depth"], 20)

        fetch.return_value = response(["orbit", ["orbit game", "orbit calculator"]])
        self.assertEqual(SerpClient().fetch_autocomplete("orbit"), ["orbit game", "orbit calculator"])
        fetch.side_effect = URLError("offline")
        self.assertEqual(SerpClient().fetch_autocomplete("orbit"), [])


class ComboLoopTests(unittest.TestCase):
    def test_extract_peer_domains(self):
        snapshots = [
            SerpSnapshot("orbit", items=[
                SerpItem(4, "", "https://below-cutoff.test", "below-cutoff.test"),
                SerpItem(3, "", "https://example.com/tool", "WWW.Example.com"),
                SerpItem(1, "", "https://en.wikipedia.org/wiki/Orbit", "en.wikipedia.org"),
                SerpItem(2, "", "https://www.youtube.com/watch?v=x", "youtube.com"),
            ]),
            SerpSnapshot("orbit tool", items=[
                SerpItem(1, "", "https://example.com/other", "example.com"),
                SerpItem(2, "", "https://tools.example.co.uk/editor", ""),
                SerpItem(3, "", "https://store.steampowered.com/", "store.steampowered.com"),
            ]),
        ]
        self.assertEqual(ComboLoopCollector.extract_peer_domains(snapshots), ["example.com", "tools.example.co.uk"])
        self.assertEqual(ComboLoopCollector.extract_peer_domains(snapshots, top_n_per_serp=0), [])

    @patch.object(SitemapWatcher, "fetch_sitemap_urls")
    def test_collect_from_domains_with_watcher(self, fetch):
        fetch.side_effect = [[], [
            "https://example.com/about", "https://example.com/tools/pdf-converter",
            "https://example.com/tools/pdf-converter",
        ]]
        collector = ComboLoopCollector(SitemapWatcher())
        signal, = collector.collect_from_domains(["WWW.Example.com", "example.com", "github.com"], site_type_hint="tool")
        self.assertEqual((signal.keyword, signal.source, signal.site_type_hint), ("pdf converter", "combo_loop", "tool"))
        self.assertEqual(signal.source_url, "https://example.com/tools/pdf-converter")
        self.assertEqual(signal.raw_meta, {"domain": "example.com", "site_url": "https://example.com/sitemap_index.xml"})
        self.assertTrue(signal.discovered_at)
        self.assertEqual(fetch.call_args_list, [
            call("https://example.com/sitemap.xml", 50), call("https://example.com/sitemap_index.xml", 50),
        ])

    @patch("urllib.request.urlopen")
    def test_sitemap_fallback_and_db_deduplication(self, fetch):
        xml = b"<urlset><url><loc>/game/orbit-runner</loc></url><url><loc>/game/star-runner</loc></url></urlset>"
        fetch.side_effect = [URLError("missing"), response(xml), response(xml)]
        collector = ComboLoopCollector(timeout=7)
        with RadarDB(":memory:") as db:
            signals = collector.collect_from_domains(["example.com"], db, "game", max_urls_per_site=1)
            self.assertEqual([signal.keyword for signal in signals], ["orbit runner"])
            self.assertEqual(collector.collect_from_domains(["example.com"], db, "game", max_urls_per_site=1), [])
        self.assertEqual([req.args[0].full_url for req in fetch.call_args_list], [
            "https://example.com/sitemap.xml", "https://example.com/sitemap_index.xml",
            "https://example.com/sitemap.xml",
        ])
        self.assertTrue(all(req.kwargs["timeout"] == 7 for req in fetch.call_args_list))


class CsvKeywordImporterTests(unittest.TestCase):
    def test_import_provider_exports(self):
        for header, data, expected in [
            ("Keyword,Volume,Keyword Difficulty,CPC", 'PDF Converter,"45,000",25,$1.25', (45000, 25.0, 1.25)),
            ("QUERY,Search Volume,KD,CPC (USD)", "Image Crop,10K,15,0.25", (10000, 15.0, 0.25)),
            ("Search term,Avg. monthly searches,Competition (indexed value),Top of page bid (high range)",
             "Text Tools,1.5M,70,$2.75", (1500000, 70.0, 2.75)),
        ]:
            with self.subTest(header=header), TemporaryDirectory() as folder:
                path = Path(folder) / "keywords.csv"
                path.write_text(f"{header}\n{data}\n", encoding="utf-8-sig")
                (signal, snapshot), = CsvKeywordImporter().import_file(str(path), site_type="tool")
                self.assertEqual(signal.keyword, data.split(",")[0])
                self.assertEqual((signal.source, signal.site_type_hint), ("csv_import", "tool"))
                self.assertEqual(snapshot.provider, "csv_import")
                self.assertEqual(snapshot.keyword, signal.keyword)
                self.assertEqual((snapshot.search_volume_us, snapshot.keyword_difficulty, snapshot.cpc_usd), expected)
                self.assertEqual(signal.raw_meta, dict(zip(("volume", "kd", "cpc"), expected, strict=True)))

    def test_numeric_and_navigational_filters(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "keywords.csv"
            path.write_text(
                "Term,Monthly Searches,Difficulty,CPC\n"
                "crop image,100,30,1.25\n"
                "loginless crop,100,30,1.25\n"
                "low volume,99,30,1.25\n"
                "high kd,100,31,1.25\n"
                "low cpc,100,30,1.24\n"
                "missing metrics,N/A,,\n"
                "portal login,100,30,1.25\n"
                "portal sign in,100,30,1.25\n"
                "portal official website,100,30,1.25\n"
                "portal customer service,100,30,1.25\n"
                "ACME,100,30,1.25\n"
                "Acme   Tools,100,30,1.25\n"
                "acmeology,100,30,1.25\n"
                ",100,30,1.25\n",
                encoding="utf-8",
            )
            importer = CsvKeywordImporter()
            options = {"min_volume": 100, "max_kd": 30, "min_cpc": 1.25, "exclude_brands": {"Acme"}}
            self.assertEqual([signal.keyword for signal, _ in importer.import_file(path, **options)], [
                "crop image", "loginless crop", "acmeology",
            ])
            unfiltered = dict(
                (signal.keyword, snapshot)
                for signal, snapshot in importer.import_file(path, exclude_navigational=False, exclude_brands={"acme"})
            )
            self.assertIn("portal login", unfiltered)
            self.assertIn("Acme   Tools", unfiltered)
            self.assertIsNone(unfiltered["missing metrics"].search_volume_us)


class PubSpyTests(unittest.TestCase):
    def test_domain_to_keyword_skips_slogans(self):
        keyword = PubSpyWatcher.domain_to_keyword
        self.assertEqual(keyword("example.com", "HEIC to JPG Converter | Free", "HEIC to JPG. Done in seconds."),
                         "heic to jpg converter")
        self.assertEqual(keyword("heic-converter.com", "Try it! Convert everything", "Convert images now?"),
                         "heic converter")
        self.assertEqual(keyword("example.com", "Image Converter", "One two three four five six"), "image converter")

    @patch.object(PubSpyWatcher, "probe_homepage", return_value={"title": "Orbit Tool"})
    @patch.object(PubSpyWatcher, "fetch_entries")
    def test_prolific_publishers(self, fetch, probe):
        rows = [
            ("anchor.com", "2025-01-01", 6000, ["pub-anchor"]),
            ("orbit-tool.com", "2026-11-18", 0, ["pub-anchor", "pub-unknown"]),
            ("second-tool.com", "2026-11-01", 0, ["pub-anchor"]),
            ("old-tool.com", "2026-10-01", 0, ["pub-anchor"]),
            ("active-one.com", "2026-09-01", 20, ["pub-active"]),
            ("active-two.com", "2026-09-02", 30, ["pub-active"]),
            ("active-tool.com", "2026-11-10", 0, ["pub-active"]),
            ("unproven.com", "2026-11-15", 20, ["pub-unknown"]),
        ]
        fetch.return_value = ("2026-11-20", [
            dict(domain=domain, registered=registered, traffic_num=traffic, publishers=publishers)
            for domain, registered, traffic, publishers in rows
        ])
        watcher = PubSpyWatcher()
        signals = watcher.find_prolific_publishers(probe_top=1)
        self.assertEqual([signal.raw_meta["domain"] for signal in signals], [
            "orbit-tool.com", "active-tool.com", "second-tool.com",
        ])
        self.assertEqual({signal.source for signal in signals}, {"pubspy_publisher_cluster"})
        self.assertEqual(signals[0].keyword, "orbit tool")
        self.assertEqual(signals[0].raw_meta["matched_publishers"], ["pub-anchor"])
        self.assertEqual(signals[0].raw_meta["anchor_domains"], ["anchor.com"])
        self.assertEqual(signals[1].raw_meta["anchor_domains"], ["active-one.com", "active-two.com"])
        probe.assert_called_once_with("orbit-tool.com")
        self.assertEqual(len(watcher.find_prolific_publishers(limit=1, probe_top=0)), 1)

    @patch("urllib.request.urlopen")
    def test_parse_dedup_filter_and_homepage_probe(self, fetch):
        sample_rows = [
            ["pantonebirthchart.com", "pub-1", "2026-11-06", "7.8K/mo", "7810", "2026-09-01", "", "", "", "", "fresh"],
            ["pantonebirthchart.com", "pub-2", "2026-11-06", "5.0K/mo", "5000", "2026-09-01", "", "", "", "", "fresh"],
            ["slotbound-wiki.wiki", "pub-3", "2026-11-16", "", "", "", "", "", "", "", "pending"],
            ["sprunkiphase7.com", "pub-4", "2026-11-18", "", "", "", "", "", "", "", "pending"],
            ["oldsite.com", "pub-5", "2026-08-01", "50K/mo", "50000", "2026-09-01", "", "", "", "", "fresh"],
        ]
        pubspy_html = (
            '<html><time>2026-11-20</time>'
            f'<script type="application/json" id="csv-data">{json.dumps(sample_rows)}</script></html>'
        ).encode("utf-8")

        def fake_open(req, timeout=15):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "pubspy-domains" in url:
                return response(pubspy_html)
            if "pantonebirthchart.com" in url:
                return response(b"<html><head><title>Pantone Birth Chart Generator | Free</title></head><body><h1>Pantone Birth Chart</h1></body></html>")
            if "slotbound-wiki.wiki" in url:
                return response(b"<html><head><title>Slotbound Wiki & Codes Guide</title></head></html>")
            if "sprunkiphase7.com" in url:
                return response(b"<html><head><title>Sprunki Phase 7 - Play Game Online</title></head></html>")
            raise URLError("not mocked")

        fetch.side_effect = fake_open
        watcher = PubSpyWatcher(timeout=5)
        signals = watcher.collect(days=30, min_traffic=0, limit=10, probe_top=10)

        domains = [s.raw_meta["domain"] for s in signals]
        self.assertEqual(domains, ["pantonebirthchart.com", "sprunkiphase7.com", "slotbound-wiki.wiki"])
        self.assertEqual(signals[0].raw_meta["traffic_num"], 7810)
        self.assertEqual(signals[0].raw_meta["publishers"], ["pub-1", "pub-2"])
        self.assertEqual(signals[0].site_type_hint, "tool")
        self.assertEqual(signals[1].site_type_hint, "game")
        self.assertEqual(signals[2].site_type_hint, "guide")
        self.assertEqual(signals[0].keyword, "pantone birth chart")

        tool_only = watcher.collect(days=30, min_traffic=1000, limit=10, probe_top=5, site_type="tool")
        self.assertEqual(len(tool_only), 1)
        self.assertEqual(tool_only[0].raw_meta["domain"], "pantonebirthchart.com")


class OpenSourceTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_steam_trending(self, fetch):
        game = {"id": 12, "name": "Neon Drift"}
        fetch.return_value = response({
            "top_sellers": {"items": [game]},
            "new_releases": {"items": [game, {"id": 34, "name": "Star Runner"}]},
            "coming_soon": {"items": [{"id": 56, "name": "Orbit"}]},
        })
        signals = OpenSourceCollector().collect_steam_trending()
        self.assertEqual([s.keyword for s in signals], ["Neon Drift wiki", "Star Runner wiki", "Orbit wiki"])
        self.assertEqual((signals[0].source, signals[0].site_type_hint), ("steam_trending", "guide"))
        self.assertEqual(signals[0].source_url, "https://store.steampowered.com/app/12/")
        self.assertEqual(signals[0].raw_meta, {"game_name": "Neon Drift", "steam_appid": 12, "bucket": "top_sellers"})
        self.assertEqual(signals[-1].raw_meta["bucket"], "coming_soon")

    @patch("urllib.request.urlopen")
    def test_hn_show(self, fetch):
        fetch.return_value = response({"hits": [
            {"title": "Ask HN: Orbit"},
            {"title": "Show HN: PDF &amp; Image Converter – share files quickly", "objectID": "42"},
        ]})
        signal, = OpenSourceCollector().collect_hn_show()
        self.assertEqual((signal.keyword, signal.source, signal.site_type_hint), (
            "PDF & Image Converter", "hn_show", "tool",
        ))
        self.assertEqual(signal.source_url, "https://news.ycombinator.com/item?id=42")

    @patch("urllib.request.urlopen")
    def test_github_recent_ai(self, fetch):
        fetch.return_value = response({"items": [{
            "name": "orbit-ai", "html_url": "https://github.com/example/orbit-ai",
            "stargazers_count": 50, "description": "Orbit tools", "created_at": "2026-11-29T00:00:00Z",
        }]})
        signal, = OpenSourceCollector().collect_github_recent_ai()
        self.assertEqual((signal.keyword, signal.source, signal.site_type_hint), ("orbit ai", "github_recent_ai", "tool"))
        self.assertEqual(signal.raw_meta, {"stars": 50, "description": "Orbit tools"})
        query = parse_qs(urlsplit(fetch.call_args.args[0].full_url).query)
        cutoff = (datetime.now(UTC).date() - timedelta(days=14)).isoformat()
        self.assertEqual(query, {
            "q": [f"ai OR generator OR converter created:>{cutoff}"],
            "sort": ["stars"], "order": ["desc"], "per_page": ["30"],
        })

    @patch("urllib.request.urlopen")
    def test_collect_all_isolates_network_and_http_errors(self, fetch):
        fetch.side_effect = [
            URLError("offline"), HTTPError("https://hn.algolia.com", 429, "rate limit", None, None),
            response({"hits": [{"title": "Ask HN: Any tool to compare invoices?", "objectID": "42"}]}),
            response({"items": [{"name": "orbit"}]}),
        ]
        collector = OpenSourceCollector()
        signals = collector.collect_all()
        self.assertEqual([s.source for s in signals], ["community_pain_point", "github_recent_ai"])
        self.assertEqual(signals[0].raw_meta["demand_evidence"], "Ask HN: Any tool to compare invoices?")
        self.assertEqual(collector.collect_all([]), [])
        self.assertEqual(fetch.call_count, 4)


class CalibratedAuditHelperTests(unittest.TestCase):
    def test_analyze_monthly_volumes_detects_post_peak_collapse_and_steady_decay(self) -> None:
        from keyword_radar.collectors.google_ads_client import analyze_monthly_volumes

        # Pantone-like spike (60,500 -> 880)
        spike_months = [
            {"year": 2025, "month": "NOVEMBER", "monthly_searches": 1000},
            {"year": 2025, "month": "DECEMBER", "monthly_searches": 1300},
            {"year": 2026, "month": "JANUARY", "monthly_searches": 1600},
            {"year": 2026, "month": "JUNE", "monthly_searches": 2400},
            {"year": 2026, "month": "JULY", "monthly_searches": 60500},
            {"year": 2026, "month": "AUGUST", "monthly_searches": 12100},
            {"year": 2026, "month": "SEPTEMBER", "monthly_searches": 2400},
            {"year": 2026, "month": "OCTOBER", "monthly_searches": 880},
        ]
        res_spike = analyze_monthly_volumes(spike_months, avg_monthly_searches=5400)
        self.assertTrue(res_spike["is_post_peak_collapse"])
        self.assertEqual(res_spike["peak_month_volume"], 60500)
        self.assertEqual(res_spike["latest_month_volume"], 880)
        self.assertLessEqual(res_spike["drop_from_peak_pct"], -95.0)
        self.assertTrue(res_spike["demand_verified"])

        # Steady decay (1,000 -> 480)
        decay_months = [
            {"year": 2025, "month": "NOVEMBER", "monthly_searches": 1000},
            {"year": 2025, "month": "DECEMBER", "monthly_searches": 1000},
            {"year": 2026, "month": "JANUARY", "monthly_searches": 720},
            {"year": 2026, "month": "FEBRUARY", "monthly_searches": 1600},
            {"year": 2026, "month": "AUGUST", "monthly_searches": 480},
            {"year": 2026, "month": "SEPTEMBER", "monthly_searches": 390},
            {"year": 2026, "month": "OCTOBER", "monthly_searches": 480},
        ]
        res_decay = analyze_monthly_volumes(decay_months, avg_monthly_searches=720)
        self.assertTrue(res_decay["is_post_peak_collapse"])
        self.assertLessEqual(res_decay["recent_vs_earlier_pct"], -40.0)

        # Unverified planner null
        res_null = analyze_monthly_volumes([], avg_monthly_searches=None)
        self.assertFalse(res_null["demand_verified"])
        self.assertFalse(res_null["is_post_peak_collapse"])

    def test_serp_with_board_metrics_computes_contestable_slots(self) -> None:
        from keyword_radar.models import SerpItem

        items = [
            SerpItem(position=1, url="https://youtube.com/watch?v=1", domain="youtube.com", title="Video 1", is_homepage=False),
            SerpItem(position=2, url="https://youtube.com/watch?v=2", domain="youtube.com", title="Video 2", is_homepage=False),
            SerpItem(position=3, url="https://youtube.com/watch?v=3", domain="youtube.com", title="Video 3", is_homepage=False),
            SerpItem(position=4, url="https://youtube.com/watch?v=4", domain="youtube.com", title="Video 4", is_homepage=False),
            SerpItem(position=5, url="https://youtube.com/watch?v=5", domain="youtube.com", title="Video 5", is_homepage=False),
            SerpItem(position=6, url="https://reddit.com/r/robrun/1", domain="reddit.com", title="Thread", is_homepage=False),
            SerpItem(position=7, url="https://timesaver.gg/rob-run", domain="timesaver.gg", title="Guide", is_homepage=False, is_dedicated_page=True),
            SerpItem(position=8, url="https://niche1.com/", domain="niche1.com", title="Guide", is_homepage=True),
            SerpItem(position=9, url="https://niche2.com/guide", domain="niche2.com", title="Guide", is_homepage=False),
            SerpItem(position=10, url="https://niche3.com/guide", domain="niche3.com", title="Guide", is_homepage=False),
        ]
        client = SerpClient()
        snap = client._with_board_metrics(SerpSnapshot(keyword="rob run guide", items=items, provider="serper"), enrich_domain_age=False)
        self.assertEqual(snap.contestable_slots, 4)


class AhrefsDrClientTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_fetch_nested_and_sqlite_cache_and_429_retry(self, fetch):
        from keyword_radar.collectors.ahrefs_dr_client import AhrefsDrClient

        url = "https://api.ahrefs.com/v3/public/domain-rating-free?target=example.com&version=dr3&output=json"
        fetch.side_effect = [
            HTTPError(url, 429, "Too Many Requests", {"Retry-After": "0"}, None),
            response({"domain_rating": {"domain_rating": 42.5, "license": "http://ahrefs.com/legal/domain-rating-license"}}),
            response({"domain_rating": 0.0}),
        ]
        with RadarDB(":memory:") as db:
            client = AhrefsDrClient(api_key="test-secret-key", db=db, min_interval_sec=0.0)
            r1 = client.fetch_domain_rating("https://www.example.com/tool")
            self.assertEqual(r1["domain"], "example.com")
            self.assertEqual(r1["domain_rating"], 42.5)
            self.assertFalse(r1["cached"])
            self.assertEqual(r1["attribution"], "Domain Rating by Ahrefs")

            # Second call hits in-memory cache
            r2 = client.fetch_domain_rating("example.com")
            self.assertTrue(r2["cached"])
            self.assertEqual(r2["domain_rating"], 42.5)

            # Fresh client instance hits SQLite cache without HTTP call
            client2 = AhrefsDrClient(api_key="", db=db, min_interval_sec=0.0)
            r3 = client2.fetch_domain_rating("example.com")
            self.assertTrue(r3["cached"])
            self.assertEqual(r3["domain_rating"], 42.5)

            # Batch deduplicates and handles flat payload
            batch = client.fetch_batch(["example.com", "https://newsite.org/", "www.newsite.org"])
            self.assertEqual(batch, {"example.com": 42.5, "newsite.org": 0.0})
            self.assertEqual(fetch.call_count, 3)

    def test_unconfigured_client_returns_graceful_error(self):
        from keyword_radar.collectors.ahrefs_dr_client import AhrefsDrClient

        client = AhrefsDrClient(api_key="", min_interval_sec=0.0)
        res = client.fetch_domain_rating("example.com")
        self.assertIsNone(res["domain_rating"])
        self.assertIn("not configured", res["error"])


class NewRadarSourcesTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_roblox_trending_and_knowyourmeme_rss(self, fetch):
        roblox_payload = {
            "sorts": [{
                "sortId": "up-and-coming",
                "games": [
                    {"name": "[DAY 1] Adopt Me!", "playerCount": 500000, "rootPlaceId": 1},
                    {"name": "[UPD 2] Sol's RNG x Ado!", "playerCount": 60991, "rootPlaceId": 222},
                    {"name": "Tiny Game", "playerCount": 50, "rootPlaceId": 333},
                ],
            }]
        }
        kym_rss = (
            b'<?xml version="1.0" encoding="UTF-8"?><rss><channel>'
            b"<item><title>What Is The 'Jupiter Incident' Meme? - Know Your Meme</title><link>https://kym/1</link></item>"
            b"<item><title>O Algo Keys - Know Your Meme</title><link>https://kym/2</link></item>"
            b"<item><title>Huss (Slang) - Know Your Meme</title><link>https://kym/3</link></item>"
            b"</channel></rss>"
        )
        fetch.side_effect = [response(roblox_payload), response(kym_rss)]
        collector = OpenSourceCollector()
        rbx = collector.collect_roblox_trending(limit=10, min_players=500)
        self.assertEqual(len(rbx), 1)
        self.assertEqual(rbx[0].keyword, "Sol's RNG x Ado wiki")
        self.assertEqual(rbx[0].source, "roblox_trending")
        self.assertEqual(rbx[0].raw_meta["player_count"], 60991)

        kym = collector.collect_knowyourmeme_trending(limit=10)
        self.assertEqual([s.keyword for s in kym], ["O Algo Keys", "Huss"])
        self.assertEqual({s.source for s in kym}, {"knowyourmeme_trending"})

    @patch.object(RdapClient, "lookup_domain_age")
    @patch.object(PubSpyWatcher, "probe_homepage")
    @patch("urllib.request.urlopen")
    def test_backlink_comment_radar_extracts_diffs_and_filters_age(self, fetch, probe, rdap):
        from keyword_radar.collectors.backlink_comment_radar import BacklinkCommentRadar, extract_outbound_links

        html = (
            '<html><body>'
            '<a href="https://hostblog.com/about">Self</a>'
            '<a href="https://wordpress.org/">WP</a>'
            '<a href="https://freshgame.app/">Fresh Game</a>'
            '<a href="https://oldnews.org/">Old News</a>'
            '<a href="https://seenbefore.io/">Seen Before</a>'
            '</body></html>'
        )
        links = extract_outbound_links(html, "https://hostblog.com/post-1")
        self.assertEqual([l["domain"] for l in links], ["freshgame.app", "oldnews.org", "seenbefore.io"])

        fetch.return_value = response(html.encode("utf-8"))
        probe.side_effect = lambda dom: {
            "freshgame.app": {"title": "Fresh Game Online - Play Free", "h1": "Fresh Game"},
            "oldnews.org": {"title": "Old News Portal", "h1": ""},
            "seenbefore.io": {"title": "Seen Before Tool", "h1": ""},
        }.get(dom, {})
        rdap.side_effect = lambda dom: {
            "freshgame.app": {"registration_date": "2026-11-30", "domain_age_days": 2},
            "oldnews.org": {"registration_date": "2010-01-01", "domain_age_days": 5800},
            "seenbefore.io": {"registration_date": "2026-11-20", "domain_age_days": 12},
        }[dom]

        with RadarDB(":memory:") as db:
            db.record_backlink_domains(["seenbefore.io"])
            res = BacklinkCommentRadar(max_workers=1).scan(
                ["https://hostblog.com/post-1"], db=db, max_pages=5, probe_top=5, limit=10, max_domain_age_days=180
            )
            self.assertEqual(res["pages_ok"], 1)
            self.assertEqual(res["new_domains"], 2)  # freshgame.app + oldnews.org before age filter
            kws = [(s.raw_meta["domain"], s.raw_meta["status"], s.keyword) for s in res["signals"]]
            self.assertEqual(kws, [
                ("freshgame.app", "纯新冒头", "fresh game"),
                ("seenbefore.io", "持续铺链", "seen before tool"),
            ])
            # Baseline should now include freshgame.app
            self.assertIn("freshgame.app", db.get_seen_backlink_domains())

    @patch("urllib.request.urlopen")
    def test_google_ads_cny_currency_detection_converts_bids_to_usd(self, fetch):
        client = GoogleAdsClient(
            client_id="cid", client_secret="csec", refresh_token="rt",
            customer_id="3866830021", developer_token="dt",
        )
        fetch.side_effect = [
            response({"access_token": "tok"}),
            response({"results": [{"customer": {"currencyCode": "CNY"}}]}),
            response({"rates": {"CNY": 6.6646}}),
            response({"results": [{
                "text": "arrow puzzle",
                "keywordMetrics": {
                    "avgMonthlySearches": "3600",
                    "lowTopOfPageBidMicros": "5260000",
                    "highTopOfPageBidMicros": "29550000",
                },
            }]}),
        ]
        res = client.fetch_historical_metrics(["arrow puzzle"], detect_currency=True)
        self.assertEqual(res["currency_code"], "CNY")
        self.assertAlmostEqual(res["fx_rate_per_usd"], 6.6646, places=4)
        row = res["results"][0]
        self.assertEqual(row["bid_currency"], "CNY")
        self.assertEqual(row["low_top_of_page_bid_local"], 5.26)
        self.assertEqual(row["high_top_of_page_bid_local"], 29.55)
        self.assertEqual(row["low_top_of_page_bid_usd"], 0.79)
        self.assertEqual(row["high_top_of_page_bid_usd"], 4.43)

    @patch("urllib.request.urlopen")
    def test_google_sheets_sync_upsert_preserves_history(self, fetch):
        from keyword_radar.integrations.google_sheets_sync import GoogleSheetsSync, DISCOVERY_HEADERS

        with TemporaryDirectory() as tmp:
            tok_path = Path(tmp) / "tok.json"
            tok_path.write_text(json.dumps({
                "client_id": "cid", "client_secret": "csec",
                "refresh_token": "rt", "token_uri": "https://oauth2.googleapis.com/token",
            }), encoding="utf-8")
            fetch.side_effect = [
                response({"access_token": "at_fresh", "expires_in": 3600}),
                response({"sheets": [{"properties": {"title": "找词雷达池", "sheetId": 77}}]}),
                response({"values": [
                    DISCOVERY_HEADERS,
                    ["2026-12-01", "arrow puzzle", "箭头益智解谜", "游戏站需求", "游戏站", "博客评论外链池", "arrowpuzzle.org", "2026-05-01", "3600", "5400", "$0.79~$4.43", "https://arrowpuzzle.org", "旧备注"],
                ]}),
                response({}),  # clear
                response({}),  # put
                response({}),  # format_header
            ]
            sync = GoogleSheetsSync(sheet_id="sheet123", token_path=tok_path)
            res = sync.sync_discovery_signals([
                {"keyword": "arrow puzzle", "site_type": "game", "source": "backlink_comment_radar", "discovered_at": "2026-12-03"},
                {"keyword": "murdoku", "site_type": "game", "source": "backlink_comment_radar", "discovered_at": "2026-12-03", "domain": "murdokuguide.com"},
            ])
            self.assertEqual(res["added"], 1)
            self.assertEqual(res["updated"], 1)
            self.assertEqual(res["total_rows"], 2)


if __name__ == "__main__":
    unittest.main()
