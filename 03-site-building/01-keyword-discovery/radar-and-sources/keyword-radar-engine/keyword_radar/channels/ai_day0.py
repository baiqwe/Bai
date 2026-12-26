"""Channel A: AI Day-0 intelligence (TestingCatalog RSS, fal.ai, OpenRouter, Hugging Face, local archive)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import unescape
import json
from pathlib import Path
import re
from typing import Any
from urllib import request
from urllib.error import HTTPError

from ..collectors.tech_feeds import TechFeedCollector
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "ai_day0"
CHANNEL_NAME = "A-AI Day-0 情报"

DEFAULT_AI_ARCHIVE = Path("/opt/data/home/.orca/bots/bot/data/ai_intelligence/archive.jsonl")

_TESTING_CATALOG_RSS = "https://www.testingcatalog.com/rss/"
_FAL_MODELS_API = "https://api.fal.ai/v1/models"
_OPENROUTER_MODELS_API = "https://openrouter.ai/api/v1/models"

_MODEL_EXTRACT_RE = re.compile(
    r"\b("
    r"Nano Banana \d+(?:\.\d+)?|Neon Banana|Black Falcon|HappyWan|"
    r"Wan \d+(?:\.\d+)?|GPT[- ]?\d+(?:\.\d+)?(?:\s+[A-Z][a-z]+)?|"
    r"Grok \d+(?:\.\d+)?|Claude [A-Z][a-z]+ \d+(?:\.\d+)?|"
    r"Gemini \d+(?:\.\d+)?(?:\s+[A-Z][a-z]+)?|"
    r"Seedance \d+(?:\.\d+)?|Seedream \d+(?:\.\d+)?|"
    r"Kling \d+(?:\.\d+)?(?:\s+[A-Z][a-z]+)?|Veo \d+(?:\.\d+)?|"
    r"PixelBots|Inkling \d+(?:\s+Mini)?|Flow Agent|Auto router"
    r")\b"
)


def _http_get_text(url: str, timeout: int = 15, user_agent: str = "KeywordRadar/1.0") -> tuple[int, str]:
    req = request.Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            return int(getattr(resp, "status", 200)), resp.read().decode("utf-8", errors="ignore")
    except HTTPError as exc:
        code = int(exc.code)
        exc.close()
        return code, ""


def _collect_testing_catalog(
    timeout: int, user_agent: str, warnings: list[str]
) -> list[ChannelSignal]:
    signals: list[ChannelSignal] = []
    try:
        status, body = _http_get_text(_TESTING_CATALOG_RSS, timeout=timeout, user_agent=user_agent)
        if status != 200 or not body:
            warnings.append(f"TestingCatalog RSS: HTTP {status}")
            return signals
        for item in re.findall(r"<item>(.*?)</item>", body, re.S)[:15]:
            tm = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", item, re.S)
            lm = re.search(r"<link>(.*?)</link>", item, re.S)
            dm = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", item, re.S)
            title = unescape(tm.group(1).strip()) if tm else ""
            link = (lm.group(1).strip() if lm else "") or _TESTING_CATALOG_RSS
            desc = " ".join(re.sub(r"<[^>]+>", " ", unescape(dm.group(1))).split())[:180] if dm else ""
            if not title:
                continue
            m_mod = _MODEL_EXTRACT_RE.search(f"{title} {desc}")
            name = m_mod.group(1) if m_mod else title[:45]
            signals.append(ChannelSignal(
                keyword=name,
                generic_term="",
                channel=CHANNEL_ID,
                source="testingcatalog_rss",
                source_url=link,
                evidence_text=f"{title} — {desc[:110]}" if desc else title,
                heat_score=85 if m_mod else 70,
                heat_label="TestingCatalog 首发/拆包",
                site_type_hint="tool",
                raw_meta={"sub_channel": "A-Day0情报(TestingCatalog)", "article_title": title},
            ))
    except Exception as exc:
        warnings.append(f"TestingCatalog RSS: {type(exc).__name__}: {str(exc)[:100]}")
    return signals


def _collect_fal_models(
    cutoff: datetime, timeout: int, user_agent: str, warnings: list[str]
) -> list[ChannelSignal]:
    signals: list[ChannelSignal] = []
    cutoff_str = cutoff.strftime("%Y-%m-%d")
    try:
        cursor: str | None = None
        for _ in range(3):
            url = f"{_FAL_MODELS_API}?cursor={cursor}" if cursor else _FAL_MODELS_API
            status, body = _http_get_text(url, timeout=timeout, user_agent=user_agent)
            if status != 200 or not body:
                warnings.append(f"fal.ai catalog: HTTP {status}")
                break
            payload = json.loads(body)
            for model in payload.get("models") or []:
                meta = model.get("metadata") or {}
                dstr = str(meta.get("date") or meta.get("updated_at") or "")
                if dstr[:10] < cutoff_str:
                    continue
                dname = str(meta.get("display_name") or model.get("endpoint_id") or "").strip()
                if not dname:
                    continue
                signals.append(ChannelSignal(
                    keyword=dname[:45],
                    generic_term="",
                    channel=CHANNEL_ID,
                    source="fal_ai_catalog",
                    source_url=str(meta.get("model_url") or f"https://fal.ai/models/{model.get('endpoint_id', '')}"),
                    evidence_text=f"category={meta.get('category', '')}; {str(meta.get('description') or '')[:110]}",
                    heat_score=78,
                    heat_label=f"fal.ai 上新 ({dstr[:10]})",
                    site_type_hint="tool",
                    raw_meta={"sub_channel": "A-API目录(fal.ai)", "category": meta.get("category", "")},
                ))
            cursor = payload.get("next_cursor")
            if not cursor or not payload.get("has_more"):
                break
    except Exception as exc:
        warnings.append(f"fal.ai catalog: {type(exc).__name__}: {str(exc)[:100]}")
    return signals


def _collect_openrouter_models(
    cutoff: datetime, timeout: int, user_agent: str, warnings: list[str]
) -> list[ChannelSignal]:
    signals: list[ChannelSignal] = []
    cutoff_ts = cutoff.timestamp()
    try:
        status, body = _http_get_text(_OPENROUTER_MODELS_API, timeout=timeout, user_agent=user_agent)
        if status != 200 or not body:
            warnings.append(f"OpenRouter catalog: HTTP {status}")
            return signals
        payload = json.loads(body)
        for model in payload.get("data") or []:
            created = float(model.get("created") or 0)
            if created < cutoff_ts:
                continue
            name = str(model.get("name") or model.get("id") or "").strip()
            if ":" in name:
                name = name.split(":", 1)[1].strip()
            if not name:
                continue
            dt_str = datetime.fromtimestamp(created, UTC).strftime("%Y-%m-%d")
            signals.append(ChannelSignal(
                keyword=name[:45],
                generic_term="",
                channel=CHANNEL_ID,
                source="openrouter_models",
                source_url=f"https://openrouter.ai/{model.get('id', '')}",
                evidence_text=f"id={model.get('id', '')}; ctx={model.get('context_length', '')}",
                heat_score=76,
                heat_label=f"OpenRouter 上新 ({dt_str})",
                site_type_hint="tool",
                raw_meta={"sub_channel": "A-API目录(OpenRouter)", "model_id": model.get("id", "")},
            ))
    except Exception as exc:
        warnings.append(f"OpenRouter catalog: {type(exc).__name__}: {str(exc)[:100]}")
    return signals


def _collect_huggingface(
    timeout: int, user_agent: str, warnings: list[str]
) -> list[ChannelSignal]:
    signals: list[ChannelSignal] = []
    try:
        collector = TechFeedCollector(timeout=timeout, user_agent=user_agent)
        for raw in collector.collect_huggingface_trending(limit=15):
            likes = int((raw.raw_meta or {}).get("likes") or 0)
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source="huggingface_spaces",
                source_url=raw.source_url,
                evidence_text=f"Hugging Face Trending Space (likes={likes})",
                heat_score=min(90, 68 + (12 if likes >= 100 else 5)),
                heat_label=f"HF 热门 Space ({likes} likes)",
                site_type_hint="tool",
                discovered_at=raw.discovered_at,
                raw_meta={**dict(raw.raw_meta), "sub_channel": "A-HF热门Space"},
            ))
    except Exception as exc:
        warnings.append(f"HuggingFace Spaces: {type(exc).__name__}: {str(exc)[:100]}")
    return signals


def _collect_local_ai_archive(
    archive_path: Path, cutoff: datetime, warnings: list[str]
) -> list[ChannelSignal]:
    signals: list[ChannelSignal] = []
    if not archive_path.exists():
        return signals
    cutoff_str = cutoff.strftime("%Y-%m-%d")
    try:
        lines = archive_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-200:]
        for line in reversed(lines):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            pub = str(rec.get("published_at") or rec.get("collected_at") or "")
            if pub[:10] < cutoff_str:
                continue
            title = str(rec.get("title") or "").strip()
            summary = str(rec.get("summary") or "").strip()
            m_mod = _MODEL_EXTRACT_RE.search(f"{title} {summary}")
            if not m_mod:
                continue
            signals.append(ChannelSignal(
                keyword=m_mod.group(1),
                generic_term="",
                channel=CHANNEL_ID,
                source="ai_intelligence_archive",
                source_url=str(rec.get("url") or ""),
                evidence_text=f"{title[:100]} — {summary[:80]}",
                heat_score=80,
                heat_label=f"AI情报归档 ({rec.get('source', '')})",
                site_type_hint="tool",
                raw_meta={"sub_channel": "A-本地AI情报归档", "category": rec.get("category", "")},
            ))
            if len(signals) >= 10:
                break
    except Exception as exc:
        warnings.append(f"AI archive: {type(exc).__name__}: {str(exc)[:100]}")
    return signals


def run_ai_day0(ctx: ChannelContext) -> ChannelResult:
    """Run Channel A: TestingCatalog + fal.ai + OpenRouter + Hugging Face + local archive."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    timeout = ctx.config.http_timeout
    ua = ctx.config.user_agent
    days = int(ctx.options.get("day0_days", 5))
    cutoff = ctx.now_utc - timedelta(days=days)

    signals: list[ChannelSignal] = []
    signals.extend(_collect_testing_catalog(timeout, ua, warnings))
    signals.extend(_collect_fal_models(cutoff, timeout, ua, warnings))
    signals.extend(_collect_openrouter_models(cutoff, timeout, ua, warnings))
    signals.extend(_collect_huggingface(timeout, ua, warnings))

    archive_path = Path(ctx.options.get("ai_archive_path") or DEFAULT_AI_ARCHIVE)
    signals.extend(_collect_local_ai_archive(archive_path, cutoff, warnings))

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
    )
