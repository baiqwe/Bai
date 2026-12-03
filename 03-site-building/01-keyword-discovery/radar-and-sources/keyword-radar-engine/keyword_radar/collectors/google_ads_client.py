"""Read historical keyword metrics from the Google Ads REST API."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib import error, parse, request

from ..config import RadarConfig
from ..models import SerpSnapshot, TrendReport
from .trends_client import TrendsClient

_OAUTH_URL = "https://oauth2.googleapis.com/token"
_ADS_URL = "https://googleads.googleapis.com/v26"
_BATCH_SIZE = 10_000
_FX_URL_TEMPLATE = "https://api.frankfurter.app/latest?from=USD&to={code}"
_FALLBACK_RATES_PER_USD: dict[str, float] = {
    "USD": 1.0,
    "CNY": 6.67,
    "HKD": 7.78,
    "EUR": 0.92,
    "GBP": 0.79,
    "JPY": 150.0,
    "CAD": 1.38,
    "AUD": 1.53,
    "SGD": 1.34,
    "TWD": 32.0,
}


def _fetch_fx_rate_per_usd(currency_code: str, timeout: int = 6, user_agent: str = "KeywordRadar/1.0") -> float:
    """Return units of `currency_code` per 1 USD (e.g., ~6.66 for CNY)."""
    code = (currency_code or "USD").strip().upper()
    if code == "USD":
        return 1.0
    try:
        req = request.Request(
            _FX_URL_TEMPLATE.format(code=parse.quote(code)),
            headers={"User-Agent": user_agent, "Accept": "application/json"},
        )
        with request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        rate = (data.get("rates") or {}).get(code)
        if rate is not None and float(rate) > 0:
            return float(rate)
    except Exception:
        pass
    return _FALLBACK_RATES_PER_USD.get(code, 1.0)


class GoogleAdsError(RuntimeError):
    pass


class GoogleAdsConfigError(GoogleAdsError):
    pass


class GoogleAdsAuthError(GoogleAdsError):
    def __init__(self, error_code: str, message: str):
        super().__init__(message)
        self.error_code = error_code
        self.message = message


class GoogleAdsCustomerError(GoogleAdsError):
    def __init__(self, customers: list[str], message: str):
        super().__init__(message)
        self.customers = customers


class GoogleAdsApiError(GoogleAdsError):
    def __init__(self, status_code: int, error_code: str, error_status: str, detail: str):
        super().__init__(f"Google Ads HTTP {status_code} ({error_code}): {detail}")
        self.status_code = status_code
        self.error_code = error_code
        self.error_status = error_status
        self.detail = detail


def _to_int_or_none(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except (ValueError, TypeError, OverflowError):
        return None


def _normalize(keyword: str) -> str:
    return " ".join(keyword.lower().split())


def _object(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _array(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


_MONTH_INDEX: dict[str, int] = {
    "JANUARY": 1, "FEBRUARY": 2, "MARCH": 3, "APRIL": 4,
    "MAY": 5, "JUNE": 6, "JULY": 7, "AUGUST": 8,
    "SEPTEMBER": 9, "OCTOBER": 10, "NOVEMBER": 11, "DECEMBER": 12,
}


def analyze_monthly_volumes(
    monthly_search_volumes: list[dict[str, Any]],
    avg_monthly_searches: int | None = None,
) -> dict[str, Any]:
    """Analyze 12-month Google Ads search volumes for post-peak collapse and seasonality."""
    entries: list[tuple[int, int, str, int]] = []
    for idx, item in enumerate(monthly_search_volumes or []):
        if not isinstance(item, dict):
            continue
        vol = _to_int_or_none(item.get("monthly_searches") if "monthly_searches" in item else item.get("monthlySearches"))
        if vol is None:
            continue
        year = _to_int_or_none(item.get("year")) or 0
        raw_month = str(item.get("month") or "").strip().upper()
        month_num = _MONTH_INDEX.get(raw_month)
        if month_num is None:
            month_num = _to_int_or_none(raw_month) or (idx + 1)
        label = f"{year:04d}-{month_num:02d}" if year > 0 else f"m{idx + 1:02d}"
        entries.append((year, month_num, label, max(0, vol)))

    if any(y > 0 for y, _, _, _ in entries):
        entries.sort(key=lambda x: (x[0], x[1]))

    vols = [e[3] for e in entries]
    if not vols:
        return {
            "months": 0,
            "series": [],
            "latest_month_volume": None,
            "latest_month_label": "",
            "first_nonzero_month": "",
            "peak_month_volume": None,
            "peak_month_label": "",
            "drop_from_peak_pct": None,
            "recent_vs_earlier_pct": None,
            "recent3_vs_prev3_pct": None,
            "is_post_peak_collapse": False,
            "is_seasonal_spike": False,
            "demand_verified": bool(avg_monthly_searches is not None and avg_monthly_searches > 0),
        }

    latest_vol = vols[-1]
    peak_idx = max(range(len(vols)), key=lambda i: vols[i])
    peak_vol = vols[peak_idx]
    peak_month_num = entries[peak_idx][1]
    peak_label = entries[peak_idx][2]

    drop_from_peak_pct: float | None = None
    if peak_vol > 0:
        drop_from_peak_pct = round(((latest_vol - peak_vol) / peak_vol) * 100.0, 1)

    recent_vs_earlier_pct: float | None = None
    if len(vols) >= 6:
        recent_avg = sum(vols[-3:]) / 3.0
        earlier = vols[:-3]
        earlier_avg = sum(earlier) / len(earlier)
        if earlier_avg > 0:
            recent_vs_earlier_pct = round(((recent_avg - earlier_avg) / earlier_avg) * 100.0, 1)

    total_vol = sum(vols)
    sorted_vols = sorted(vols)
    median_vol = sorted_vols[len(sorted_vols) // 2]
    top2_share = sum(sorted_vols[-2:]) / total_vol if total_vol > 0 else 0.0
    is_seasonal_spike = bool(
        len(vols) >= 6
        and total_vol > 0
        and top2_share >= 0.45
        and peak_vol >= max(300, (median_vol or 1) * 3)
    )

    # Catch both explosive post-viral collapses (e.g. 60,500 -> 880) and steady decay (e.g. 1,000 -> 480)
    # Q4 holiday recurring peaks (Nov/Dec when latest data is pre-holiday Oct) are seasonal, not dead collapses.
    q4_recurring_holiday = bool(is_seasonal_spike and peak_month_num in (11, 12) and entries[-1][1] < 11)
    severe_collapse = (
        not q4_recurring_holiday
        and peak_vol >= 500
        and drop_from_peak_pct is not None
        and drop_from_peak_pct <= -70.0
        and peak_idx < len(vols) - 1
        and latest_vol <= max(1000, int(peak_vol * 0.25))
    )
    steady_decay = (
        not q4_recurring_holiday
        and peak_vol >= 500
        and recent_vs_earlier_pct is not None
        and recent_vs_earlier_pct <= -40.0
        and latest_vol <= int(peak_vol * 0.60)
    )
    is_post_peak_collapse = bool(severe_collapse or steady_decay)

    demand_verified = bool(
        (avg_monthly_searches is not None and avg_monthly_searches > 0)
        or latest_vol > 0
    )
    latest_label = entries[-1][2]
    first_nonzero_month = next((e[2] for e in entries if e[3] > 0), "")
    recent3_vs_prev3_pct: float | None = None
    if len(vols) >= 6:
        r3 = sum(vols[-3:]) / 3.0
        p3 = sum(vols[-6:-3]) / 3.0
        if p3 > 0:
            recent3_vs_prev3_pct = round(((r3 - p3) / p3) * 100.0, 1)

    return {
        "months": len(vols),
        "series": vols[-12:],
        "latest_month_volume": latest_vol,
        "latest_month_label": latest_label,
        "first_nonzero_month": first_nonzero_month,
        "peak_month_volume": peak_vol,
        "peak_month_label": peak_label,
        "drop_from_peak_pct": drop_from_peak_pct,
        "recent_vs_earlier_pct": recent_vs_earlier_pct,
        "recent3_vs_prev3_pct": recent3_vs_prev3_pct,
        "is_post_peak_collapse": is_post_peak_collapse,
        "is_seasonal_spike": is_seasonal_spike,
        "demand_verified": demand_verified,
    }


class GoogleAdsClient:
    def __init__(
        self,
        client_id: str = "",
        client_secret: str = "",
        refresh_token: str = "",
        customer_id: str = "",
        login_customer_id: str = "",
        developer_token: str = "",
        timeout: int = 15,
        user_agent: str = "KeywordRadar/1.0",
        currency_code: str = "",
        fx_rate_per_usd: float | None = None,
    ):
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.customer_id = re.sub(r"\D", "", customer_id)
        self.login_customer_id = re.sub(r"\D", "", login_customer_id)
        self.developer_token = developer_token
        self.timeout = timeout
        self.user_agent = user_agent
        self.currency_code = (currency_code or "").strip().upper()
        self.fx_rate_per_usd = float(fx_rate_per_usd) if fx_rate_per_usd is not None else None

    @classmethod
    def from_config(cls, config: RadarConfig) -> GoogleAdsClient:
        return cls(
            client_id=config.google_ads_client_id,
            client_secret=config.google_ads_client_secret,
            refresh_token=config.google_ads_refresh_token,
            customer_id=config.google_ads_customer_id,
            login_customer_id=config.google_ads_login_customer_id,
            developer_token=config.google_ads_developer_token,
            timeout=config.http_timeout,
            user_agent=config.user_agent,
        )

    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret and self.refresh_token)

    def exchange_access_token(self) -> str:
        if not self.is_configured():
            raise GoogleAdsConfigError("Google Ads OAuth credentials are incomplete.")
        req = request.Request(
            _OAUTH_URL,
            data=parse.urlencode({
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": self.refresh_token,
            }).encode(),
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": self.user_agent,
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                payload = _object(json.load(response))
        except error.HTTPError as exc:
            exc.close()
            payload = {"error": "invalid_grant"}
        except (OSError, ValueError):
            payload = {}
        if payload.get("error") == "invalid_grant":
            raise GoogleAdsAuthError(
                "invalid_grant",
                "OAuth refresh_token is invalid or expired (invalid_grant); please re-authorize.",
            )
        token = payload.get("access_token")
        if isinstance(token, str) and token and not payload.get("error"):
            return token
        raise GoogleAdsAuthError("oauth_error", "Google Ads OAuth token exchange failed.")

    def _ads_headers(self, access_token: str) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "User-Agent": self.user_agent,
        }
        if self.login_customer_id:
            headers["login-customer-id"] = self.login_customer_id
        if self.developer_token:
            headers["developer-token"] = self.developer_token
        return headers

    def _parse_ads_http_error(
        self, exc: error.HTTPError, *, access_token: str = ""
    ) -> GoogleAdsApiError:
        try:
            payload = _object(json.load(exc)) if exc.fp is not None else {}
        except (OSError, ValueError):
            payload = {}

        info = _object(payload.get("error"))
        status = str(info.get("status") or exc.reason or "")
        detail = str(info.get("message") or exc.reason or "")
        code = status or str(exc.code)
        for entry in _array(info.get("details")):
            errors = _array(_object(entry).get("errors"))
            if errors:
                codes = _object(_object(errors[0]).get("errorCode"))
                if codes:
                    code = str(next(iter(codes.values())))
                    break

        credentials = (self.client_id, self.client_secret, self.refresh_token,
                       access_token, self.developer_token)
        variants = {
            form for value in credentials if value
            for form in (value, parse.quote(value, safe=""), parse.quote_plus(value))
        }
        if variants:
            pattern = re.compile("|".join(map(re.escape, sorted(variants, key=len, reverse=True))))
            code, status, detail = (pattern.sub("[redacted]", item) for item in (code, status, detail))
        return GoogleAdsApiError(exc.code, code, status, detail)

    def _request_ads(
        self, path: str, access_token: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        req = request.Request(
            f"{_ADS_URL}/{path}",
            data=json.dumps(payload).encode() if payload is not None else None,
            headers=self._ads_headers(access_token),
            method="POST" if payload is not None else "GET",
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                result = json.load(response)
            if isinstance(result, dict):
                return result
            failure = GoogleAdsError("Google Ads returned an invalid JSON response.")
        except error.HTTPError as exc:
            with exc:
                failure = self._parse_ads_http_error(exc, access_token=access_token)
        except ValueError:
            failure = GoogleAdsError("Google Ads returned an invalid JSON response.")
        except OSError:
            failure = GoogleAdsError("Google Ads request failed.")
        raise failure

    def list_accessible_customers(self, access_token: str | None = None) -> list[str]:
        token = access_token if access_token is not None else self.exchange_access_token()
        payload = self._request_ads("customers:listAccessibleCustomers", token)
        customers = []
        for name in _array(payload.get("resourceNames")):
            match = re.fullmatch(r"customers/([0-9]+)", str(name))
            if match:
                customers.append(match[1])
        return customers

    def resolve_customer_id(self, access_token: str | None = None) -> str:
        if self.customer_id:
            return self.customer_id
        customers = self.list_accessible_customers(access_token)
        if len(customers) == 1:
            return customers[0]
        if not customers:
            raise GoogleAdsCustomerError([], "No accessible Google Ads customers found.")
        raise GoogleAdsCustomerError(
            customers,
            f"Multiple accessible Google Ads customers found ({', '.join(customers)}); "
            "please set GOOGLE_ADS_CUSTOMER_ID.",
        )

    def detect_currency(self, access_token: str | None = None) -> tuple[str, float]:
        """Query Google Ads customer billing currency_code and resolve live FX rate per USD."""
        if self.currency_code and self.fx_rate_per_usd is not None:
            return self.currency_code, self.fx_rate_per_usd
        if not self.currency_code:
            try:
                token = access_token if access_token is not None else self.exchange_access_token()
                cid = self.resolve_customer_id(token)
                payload = self._request_ads(
                    f"customers/{cid}/googleAds:search",
                    token,
                    {"query": "SELECT customer.currency_code FROM customer"},
                )
                rows = payload.get("results") or []
                if rows and isinstance(rows[0], dict):
                    code = str(((rows[0].get("customer") or {}).get("currencyCode")) or "").strip().upper()
                    if code:
                        self.currency_code = code
            except Exception:
                pass
        if not self.currency_code:
            self.currency_code = "USD"
        if self.fx_rate_per_usd is None:
            self.fx_rate_per_usd = _fetch_fx_rate_per_usd(
                self.currency_code, timeout=min(self.timeout, 6), user_agent=self.user_agent
            )
        return self.currency_code, self.fx_rate_per_usd

    def fetch_historical_metrics(
        self,
        keywords: list[str],
        geo_target_constants: list[str] | None = None,
        language: str = "languageConstants/1000",
        keyword_plan_network: str = "GOOGLE_SEARCH",
        detect_currency: bool = False,
    ) -> dict[str, Any]:
        unique_keywords = list(dict.fromkeys(keyword for keyword in keywords if keyword.strip()))
        token = self.exchange_access_token()
        customer_id = self.resolve_customer_id(token)
        if detect_currency:
            currency_code, fx_rate = self.detect_currency(access_token=token)
        else:
            currency_code = self.currency_code or "USD"
            fx_rate = self.fx_rate_per_usd if self.fx_rate_per_usd is not None else (
                _FALLBACK_RATES_PER_USD.get(currency_code, 1.0) if currency_code != "USD" else 1.0
            )
        parsed_results = []
        for offset in range(0, len(unique_keywords), _BATCH_SIZE):
            data = self._request_ads(f"customers/{customer_id}:generateKeywordHistoricalMetrics", token, {
                "keywords": unique_keywords[offset:offset + _BATCH_SIZE],
                "geoTargetConstants": geo_target_constants or ["geoTargetConstants/2840"],
                "language": language,
                "keywordPlanNetwork": keyword_plan_network,
            })
            for row in data.get("results") or []:
                metrics = row.get("keywordMetrics") or {}
                low_micros = _to_int_or_none(metrics.get("lowTopOfPageBidMicros"))
                high_micros = _to_int_or_none(metrics.get("highTopOfPageBidMicros"))
                low_local = round(low_micros / 1_000_000.0, 2) if low_micros is not None else None
                high_local = round(high_micros / 1_000_000.0, 2) if high_micros is not None else None
                low_usd = round((low_micros / 1_000_000.0) / fx_rate, 2) if low_micros is not None else None
                high_usd = round((high_micros / 1_000_000.0) / fx_rate, 2) if high_micros is not None else None
                parsed_results.append({
                    "text": str(row.get("text") or ""),
                    "close_variants": [str(value) for value in (row.get("closeVariants") or []) if value],
                    "avg_monthly_searches": _to_int_or_none(metrics.get("avgMonthlySearches")),
                    "monthly_search_volumes": [
                        {
                            "year": _to_int_or_none(month.get("year")),
                            "month": str(month.get("month") or ""),
                            "monthly_searches": _to_int_or_none(month.get("monthlySearches")),
                        }
                        for month in (metrics.get("monthlySearchVolumes") or [])
                    ],
                    "competition": str(metrics.get("competition") or ""),
                    "competition_index": _to_int_or_none(metrics.get("competitionIndex")),
                    "bid_currency": currency_code,
                    "fx_rate_per_usd": round(fx_rate, 4),
                    "low_top_of_page_bid_local": low_local,
                    "high_top_of_page_bid_local": high_local,
                    "low_top_of_page_bid_usd": low_usd,
                    "high_top_of_page_bid_usd": high_usd,
                })

        by_keyword = {}
        for row in parsed_results:
            if text := _normalize(row["text"]):
                by_keyword.setdefault(text, row)
        for row in parsed_results:
            for variant in row["close_variants"]:
                if normalized := _normalize(variant):
                    by_keyword.setdefault(normalized, row)
        return {
            "customer_id": customer_id,
            "currency_code": currency_code,
            "fx_rate_per_usd": round(fx_rate, 4),
            "results": parsed_results,
            "by_keyword": by_keyword,
            "unmatched": [keyword for keyword in unique_keywords if _normalize(keyword) not in by_keyword],
        }

    def to_serp_snapshot(
        self, keyword: str, metric_row: dict[str, Any], country: str = "US", language: str = "en"
    ) -> SerpSnapshot:
        return SerpSnapshot(
            keyword=keyword,
            country=country,
            language=language,
            search_volume_us=metric_row.get("avg_monthly_searches"),
            close_variants=list(metric_row.get("close_variants") or []),
            monthly_search_volumes=list(metric_row.get("monthly_search_volumes") or []),
            provider="google_ads",
        )

    def to_trend_report(self, keyword: str, metric_row: dict[str, Any]) -> TrendReport:
        monthly_vols = list(metric_row.get("monthly_search_volumes") or [])
        avg_val = _to_int_or_none(metric_row.get("avg_monthly_searches"))
        vol_stats = analyze_monthly_volumes(monthly_vols, avg_monthly_searches=avg_val)
        series_12m = vol_stats["series"]
        stats = TrendsClient.analyze_series(series_12m, []) if len(series_12m) >= 3 else {}
        if vol_stats["is_post_peak_collapse"] and stats.get("trend_stage") != "rising":
            stats["trend_stage"] = "declining"
        if vol_stats["is_post_peak_collapse"] and vol_stats["latest_month_volume"] is not None:
            stats["estimated_daily_searches"] = round(vol_stats["latest_month_volume"] / 30)
        return TrendReport(keyword=keyword, series_12m=series_12m, provider="google_ads", **stats)

    def verify_readonly(self, sample_keywords: list[str] | None = None) -> dict[str, Any]:
        result = self.fetch_historical_metrics(
            sample_keywords or ["fers annuity calculator", "string art generator"]
        )
        return {"ok": True, "customer_id": result["customer_id"], "results": result["results"]}
