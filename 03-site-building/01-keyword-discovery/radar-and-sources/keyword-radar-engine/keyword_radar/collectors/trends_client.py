"""Google Trends collection and keyword interest analysis."""

from datetime import UTC, date, datetime
from statistics import mean
from typing import Any
from urllib import request
from urllib.parse import urlencode
from xml.etree import ElementTree
import json

from ..models import RawSignal, TrendReport, TrendStage

_SPARK_BARS = "▁▂▃▄▅▆▇█"


def _linear_slope(series: list[int]) -> float:
    if len(series) < 2:
        return 0.0
    center = (len(series) - 1) / 2
    numerator = sum((index - center) * value for index, value in enumerate(series))
    return numerator / sum((index - center) ** 2 for index in range(len(series)))


def build_sparkline(series: list[int], width: int = 18) -> str:
    """Render a compact Unicode sparkline from a numeric trend series."""
    if not series:
        return ""
    if len(series) > width > 0:
        step = len(series) / width
        sampled = [
            round(mean(series[int(i * step) : max(int(i * step) + 1, int((i + 1) * step))]))
            for i in range(width)
        ]
    else:
        sampled = list(series)
    hi = max(sampled)
    if hi <= 0:
        return _SPARK_BARS[0] * len(sampled)
    chars: list[str] = []
    for val in sampled:
        if val <= 0:
            chars.append(_SPARK_BARS[0])
        else:
            idx = min(len(_SPARK_BARS) - 1, max(1, round((val / hi) * (len(_SPARK_BARS) - 1))))
            chars.append(_SPARK_BARS[idx])
    return "".join(chars)


class TrendsClient:
    def __init__(self, serpapi_key: str = "", timeout: int = 15):
        self.serpapi_key = serpapi_key
        self.timeout = timeout

    @staticmethod
    def detect_seasonal_trap(series_12m: list[int]) -> bool:
        if len(series_12m) < 6:
            return False
        ordered = sorted(series_12m)
        return (
            sum(value <= 15 for value in ordered) * 4 >= len(ordered) * 3
            and ordered[-1] >= 60
            and mean(ordered[:-2]) <= 12
        )

    @staticmethod
    def analyze_series(
        series_12m: list[int], series_7d: list[int], gpts_series: list[int] | None = None
    ) -> dict[str, Any]:
        slope = _linear_slope(series_7d)

        size = len(series_12m)
        early = series_12m[:max(1, size * 3 // 5)]
        recent_start = size - max(1, (size + 4) // 5)
        recent = series_12m[max(0, recent_start):]
        recent_mean = mean(recent) if recent else 0

        older = series_12m[:max(0, recent_start)]
        is_resurgent = False
        if len(older) >= 2 and recent_mean >= 10:
            peak = 0
            for value in older:
                if peak >= 20 and value <= 0.4 * peak and recent_mean >= max(2 * value, 0.5 * peak):
                    is_resurgent = True
                    break
                peak = max(peak, value)
        early_mean = mean(early) if early else 0
        is_new = size >= 3 and not is_resurgent and early_mean <= 5 and recent_mean >= 10

        # The baseline must be from the same request and time window as the term.
        comparable = series_7d if gpts_series and len(gpts_series) == len(series_7d) else series_12m
        ratio = None
        if gpts_series and len(comparable) == len(gpts_series) and sum(gpts_series) > 0:
            ratio = sum(comparable) / sum(gpts_series)
        return {
            "recent_7d_slope": slope,
            "is_new_term": is_new,
            "is_resurgent": is_resurgent,
            "ratio_vs_gpts": ratio,
            "estimated_daily_searches": round(ratio * 5000) if ratio is not None else None,
        }

    @staticmethod
    def analyze_short_windows(series_24h: list[int], series_4h: list[int]) -> dict[str, Any]:
        slope_24h = _linear_slope(series_24h)
        slope_4h = _linear_slope(series_4h)

        def is_hot(series: list[int], slope: float, tail_size: int) -> bool:
            peak = max(series, default=0)
            return peak > 0 and (slope > 0.1 or mean(series[-tail_size:]) >= 0.75 * peak)

        return {
            "slope_24h": slope_24h,
            "slope_4h": slope_4h,
            "short_window_hot": is_hot(series_24h, slope_24h, 3) or is_hot(series_4h, slope_4h, 2),
        }

    @classmethod
    def analyze_90d_series(
        cls,
        series_90d: list[int],
        dates_90d: list[str] | None = None,
        series_7d: list[int] | None = None,
        gpts_series: list[int] | None = None,
        reference_date: str | None = None,
    ) -> dict[str, Any]:
        """Compute 90-day discovery metrics: first seen, breakout date, 7d % change, and stage."""
        if not series_90d:
            return {
                "first_seen_date": "",
                "age_days": None,
                "breakout_date": "",
                "pct_change_7d": None,
                "started_from_zero_7d": False,
                "trend_stage": "unknown",
                "sparkline": "",
            }

        dates = list(dates_90d or [])
        first_idx = next((i for i, v in enumerate(series_90d) if v > 0), None)
        first_seen_date = dates[first_idx] if (first_idx is not None and first_idx < len(dates)) else ""

        age_days: int | None = None
        if first_idx is not None:
            if first_seen_date and reference_date:
                try:
                    d0 = date.fromisoformat(first_seen_date[:10])
                    d1 = date.fromisoformat(reference_date[:10])
                    age_days = max(0, (d1 - d0).days)
                except ValueError:
                    age_days = max(0, len(series_90d) - 1 - first_idx)
            elif first_seen_date:
                try:
                    d0 = date.fromisoformat(first_seen_date[:10])
                    age_days = max(0, (datetime.now(UTC).date() - d0).days)
                except ValueError:
                    age_days = max(0, len(series_90d) - 1 - first_idx)
            else:
                age_days = max(0, len(series_90d) - 1 - first_idx)

        # Breakout date: largest positive single-step surge (or crossing >= 40% of 90d peak)
        peak = max(series_90d)
        breakout_idx: int | None = None
        if peak > 0 and first_idx is not None:
            best_jump = -1
            for i in range(max(1, first_idx), len(series_90d)):
                jump = series_90d[i] - series_90d[i - 1]
                if jump > best_jump and series_90d[i] >= max(10, 0.25 * peak):
                    best_jump = jump
                    breakout_idx = i
            if breakout_idx is None:
                breakout_idx = first_idx
        breakout_date = dates[breakout_idx] if (breakout_idx is not None and breakout_idx < len(dates)) else ""

        # 7-day % change & started-from-zero detection
        recent_7 = series_90d[-7:]
        prev_7 = series_90d[-14:-7] if len(series_90d) >= 14 else series_90d[: max(0, len(series_90d) - 7)]
        recent_sum = sum(recent_7)
        prev_sum = sum(prev_7)
        started_from_zero_7d = prev_sum == 0 and recent_sum > 0 and len(series_90d) > 7
        pct_change_7d: float | None = None
        if prev_sum > 0:
            pct_change_7d = round(((recent_sum - prev_sum) / prev_sum) * 100.0, 1)

        # Stage classification: rising vs peaking vs declining vs flat
        slope_series = series_7d if series_7d and len(series_7d) >= 2 else recent_7
        slope = _linear_slope(slope_series)

        peak_idx = series_90d.index(peak) if peak > 0 else 0
        tail_avg = mean(series_90d[-3:]) if len(series_90d) >= 3 else series_90d[-1]
        latest = series_90d[-1]

        stage: TrendStage
        if peak == 0:
            stage = "flat"
        elif started_from_zero_7d or (latest >= 0.78 * peak and slope > 0.1):
            stage = "rising"
        elif peak_idx < len(series_90d) - 3 and tail_avg <= 0.72 * peak:
            stage = "declining"
        elif latest >= 0.80 * peak and abs(slope) <= 0.2:
            stage = "peaking"
        elif slope > 0.15:
            stage = "rising"
        elif slope < -0.15:
            stage = "declining"
        else:
            stage = "flat"

        base_stats = cls.analyze_series(series_90d, slope_series, gpts_series)
        # If first seen within last 90 days (started from 0 in early window), mark new term
        early_zero = first_idx is not None and first_idx > 0 and mean(series_90d[:first_idx]) == 0
        if early_zero and not base_stats["is_resurgent"]:
            base_stats["is_new_term"] = True

        return {
            **base_stats,
            "first_seen_date": first_seen_date,
            "age_days": age_days,
            "breakout_date": breakout_date,
            "pct_change_7d": pct_change_7d,
            "started_from_zero_7d": started_from_zero_7d,
            "trend_stage": stage,
            "sparkline": build_sparkline(series_90d),
        }

    def fetch_rss_trending(self, geo: str = "US") -> list[RawSignal]:
        url = "https://trends.google.com/trending/rss?" + urlencode({"geo": geo})
        req = request.Request(url, headers={"User-Agent": "KeywordRadar/1.0"})
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                root = ElementTree.fromstring(response.read())
        except (OSError, ElementTree.ParseError):
            return []
        now = datetime.now(UTC).isoformat()
        signals = []
        for item in root.findall(".//{*}item"):
            title = (item.findtext("{*}title") or "").strip()
            if title:
                signals.append(RawSignal(
                    title, "trends_rss", source_url=item.findtext("{*}link") or url,
                    discovered_at=now, raw_meta={
                        "geo": geo, "approx_traffic": item.findtext("{*}approx_traffic"),
                        "pub_date": item.findtext("{*}pubDate")
                    }
                ))
        return signals

    def scan_roots_rising(self, roots: list[str], geo: str = "US", limit_per_root: int = 5) -> list[RawSignal]:
        if not self.serpapi_key or limit_per_root <= 0:
            return []
        signals = []
        discovered_at = datetime.now(UTC).isoformat()
        for root in roots:
            if not root.strip():
                continue
            try:
                payload = self._fetch(root, "today 3-m", "RELATED_QUERIES", geo=geo)
            except (OSError, ValueError):
                continue
            related = payload.get("related_queries")
            rising = related.get("rising") if isinstance(related, dict) else None
            if not isinstance(rising, list):
                continue
            source_url = "https://trends.google.com/trends/explore?" + urlencode({
                "q": root, "geo": geo, "date": "today 3-m",
            })
            queries = 0
            for row in rising:
                query = row.get("query") if isinstance(row, dict) else None
                if not isinstance(query, str) or not query.strip():
                    continue
                signals.append(RawSignal(
                    keyword=query.strip(), source="trends_roots_rising", site_type_hint="tool",
                    source_url=source_url, discovered_at=discovered_at,
                    raw_meta={"root": root, "rise_value": row.get("value")},
                ))
                queries += 1
                if queries == limit_per_root:
                    break
        return signals

    def _fetch(self, query: str, date: str, data_type: str, geo: str = "US") -> dict[str, Any]:
        params = urlencode({
            "engine": "google_trends", "api_key": self.serpapi_key, "q": query,
            "date": date, "data_type": data_type, "geo": geo,
        })
        with request.urlopen("https://serpapi.com/search.json?" + params, timeout=self.timeout) as response:
            payload = json.load(response)
        if not isinstance(payload, dict) or payload.get("error"):
            raise ValueError("SerpApi returned a Google Trends error")
        return payload

    @staticmethod
    def _series(payload: dict[str, Any]) -> tuple[list[int], list[int]]:
        primary, baseline = [], []
        for point in payload.get("interest_over_time", {}).get("timeline_data", []):
            values = point.get("values", [])
            if values:
                primary.append(int(values[0].get("extracted_value") or 0))
                if len(values) > 1:
                    baseline.append(int(values[1].get("extracted_value") or 0))
        return primary, baseline

    @staticmethod
    def _series_with_dates(payload: dict[str, Any]) -> tuple[list[int], list[int], list[str]]:
        primary, baseline, dates = [], [], []
        for point in payload.get("interest_over_time", {}).get("timeline_data", []):
            values = point.get("values", [])
            if values:
                primary.append(int(values[0].get("extracted_value") or 0))
                if len(values) > 1:
                    baseline.append(int(values[1].get("extracted_value") or 0))
                raw_date = str(point.get("date") or "")
                dates.append(raw_date[:10])
        return primary, baseline, dates

    def inspect_keyword(
        self,
        keyword: str,
        compare_with_gpts: bool = True,
        include_90d: bool = False,
        include_short_windows: bool = False,
    ) -> TrendReport:
        if not self.serpapi_key:
            return TrendReport(keyword=keyword, provider="unconfigured")
        annual = self._fetch(keyword, "today 12-m", "TIMESERIES")
        compare = compare_with_gpts and keyword.strip().lower() != "gpts"
        recent = self._fetch(f"{keyword},gpts" if compare else keyword, "now 7-d", "TIMESERIES")
        year, _ = self._series(annual)
        week, baseline = self._series(recent)
        stats = self.analyze_series(year, week, baseline if compare else None)
        series_90d: list[int] = []
        dates_90d: list[str] = []
        if include_90d:
            ninety = self._fetch(keyword, "today 3-m", "TIMESERIES")
            series_90d, _, dates_90d = self._series_with_dates(ninety)
        stats_90 = self.analyze_90d_series(
            series_90d or year,
            dates_90d=dates_90d,
            series_7d=week,
            gpts_series=baseline if compare else None,
        )
        stats.update(
            {
                "first_seen_date": stats_90["first_seen_date"],
                "age_days": stats_90["age_days"],
                "breakout_date": stats_90["breakout_date"],
                "pct_change_7d": stats_90["pct_change_7d"],
                "started_from_zero_7d": stats_90["started_from_zero_7d"],
                "trend_stage": stats_90["trend_stage"],
                "sparkline": stats_90["sparkline"],
            }
        )
        if series_90d and stats_90["is_new_term"]:
            stats["is_new_term"] = True
        if compare_with_gpts and not compare and any(week):
            stats.update(ratio_vs_gpts=1.0, estimated_daily_searches=5000)
        if include_short_windows:
            series_24h, _ = self._series(self._fetch(keyword, "now 1-d", "TIMESERIES"))
            series_4h, _ = self._series(self._fetch(keyword, "now 4-H", "TIMESERIES"))
            stats.update(self.analyze_short_windows(series_24h, series_4h))
        rising = annual.get("related_queries", {}).get("rising", [])
        return TrendReport(
            keyword=keyword,
            series_12m=year,
            series_7d=week,
            series_90d=series_90d,
            dates_90d=dates_90d,
            provider="serpapi",
            related_rising=[row["query"] for row in rising if row.get("query")],
            **stats,
        )
