"""Plugin channel registry and unified signal contract for keyword discovery."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import UTC, datetime
import re
import time
from typing import Any, Callable, Literal

from ..config import RadarConfig
from ..models import RawSignal, SiteType

ChannelStatus = Literal["ok", "partial", "warn", "error", "skipped"]

BRAND_KEYWORDS: frozenset[str] = frozenset({
    "google", "gemini", "openai", "chatgpt", "gpt", "claude", "anthropic",
    "grok", "xai", "meta", "llama", "alibaba", "qwen", "wan", "bytedance",
    "seedance", "seedream", "tiktok", "capcut", "instagram", "youtube",
    "roblox", "minecraft", "pokemon", "gta", "disney", "marvel", "x-men",
    "baki", "duolingo", "netflix", "spotify", "adobe", "figma", "apple",
    "microsoft", "nvidia", "amazon", "aws", "notebooklm", "midjourney",
    "sora", "veo", "kling", "runway", "elevenlabs", "suno", "udio",
    "minimax", "hunyuan", "ideogram", "deepseek", "perplexity", "cursor",
    "nintendo", "mario", "zelda", "fortnite", "valorant", "steam", "sony",
    "playstation", "xbox", "canva", "shopify", "wordpress",
})

MANUAL_GAP_HINTS: tuple[str, ...] = (
    "manual", "keyframe", "capcut", "alight motion", "photoshop", "blender",
    "workflow", "step-by-step", "prompt", "how to make", "diy", "no app",
    "edit by hand", "template", "tutorial", "hack", "manually", "spreadsheets",
)


@dataclass
class ChannelSignal:
    """Unified structured signal emitted by every pluggable discovery channel."""

    keyword: str
    generic_term: str
    channel: str
    source: str
    source_url: str = ""
    evidence_text: str = ""
    heat_score: int = 60
    heat_label: str = ""
    site_type_hint: SiteType | None = None
    discovered_at: str = ""
    modality: str = ""
    mod_rank: int = 0
    brand_warn: bool = False
    manual_gap: bool = False
    keyword_zh: str = ""
    explanation_zh: str = ""
    raw_meta: dict[str, Any] = field(default_factory=dict)

    def to_raw_signal(self) -> RawSignal:
        meta = dict(self.raw_meta)
        meta.update({
            "generic_term": self.generic_term,
            "channel": self.channel,
            "evidence_text": self.evidence_text,
            "heat_score": self.heat_score,
            "heat_label": self.heat_label,
            "modality": self.modality,
            "mod_rank": self.mod_rank,
            "brand_warn": self.brand_warn,
            "manual_gap": self.manual_gap,
        })
        if self.keyword_zh:
            meta["keyword_zh"] = self.keyword_zh
        if self.explanation_zh:
            meta["explanation_zh"] = self.explanation_zh
        return RawSignal(
            keyword=self.keyword,
            source=self.source,
            site_type_hint=self.site_type_hint,
            source_url=self.source_url,
            discovered_at=self.discovered_at or datetime.now(UTC).isoformat(),
            raw_meta=meta,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChannelContext:
    """Shared runtime context passed to each channel collector."""

    config: RadarConfig
    seeds: dict[str, Any] = field(default_factory=dict)
    db: Any | None = None
    offline: bool = False
    now_utc: datetime = field(default_factory=lambda: datetime.now(UTC))
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChannelResult:
    """Result + telemetry returned by a single channel execution."""

    channel_id: str
    channel_name: str
    signals: list[ChannelSignal] = field(default_factory=list)
    status: ChannelStatus = "ok"
    duration_s: float = 0.0
    warnings: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChannelSpec:
    """Registration descriptor for a pluggable discovery channel."""

    channel_id: str
    display_name: str
    description: str
    runner: Callable[[ChannelContext], ChannelResult]
    default_enabled: bool = True
    order: int = 50


def has_brand_risk(text: str) -> bool:
    low = (text or "").lower()
    for b in BRAND_KEYWORDS:
        if re.search(rf"\b{re.escape(b)}\b", low):
            return True
    return False


def has_manual_gap(text: str) -> bool:
    low = (text or "").lower()
    return any(h in low for h in MANUAL_GAP_HINTS)


def detect_modality(text: str, channel: str = "", site_type: str | None = None) -> tuple[str, int]:
    low = (text or "").lower()
    if any(k in low for k in (
        "video", "dance", "clip", "reel", "tiktok", "animation", "headbop",
        "movie", "motion", "3d", "wan", "veo", "seedance", "happywan", "black falcon",
        "photobooth", "lipsync", "lip sync", "sora", "kling",
    )):
        return "🎬 视频", 5
    if any(k in low for k in (
        "audio", "voice", "tts", "speech", "music", "song", "sound", "dub",
        "podcast", "transcribe", "stt", "asr",
    )):
        return "🎙 语音/音频", 4
    if any(k in low for k in (
        "image", "photo", "banana", "seedream", "flux", "ideogram", "svg",
        "portrait", "avatar", "face", "poster", "thumbnail", "sticker",
        "layer", "upscaler", "remover", "background", "png", "webp",
    )):
        return "🖼 图像", 3
    if channel.startswith("viral_effects"):
        return "🎬 视频", 5
    if site_type == "game" or any(k in low for k in (
        "game", "quiz", "puzzle", "wordle", "trivia", "simulator", "wiki",
        "meme", "test", "roblox", "steam", "clicker", "idle", "codes",
    )):
        return "🎮 游戏/测试", 2
    if site_type == "tool" or any(k in low for k in (
        "calculator", "converter", "generator", "parser", "formatter", "timer",
        "sheet", "pdf", "html", "map", "tool", "sdk", "agent", "api",
        "checker", "validator", "editor", "viewer", "builder", "maker",
    )):
        return "🛠 实用工具", 1
    return "📝 文本/其他", 0


def derive_generic_term(
    name: str,
    channel_id: str,
    modality: str,
    evidence: str = "",
    site_type: str | None = None,
) -> str:
    low = f"{name} {evidence}".lower()
    base = re.sub(r"\b(ai|trend|video|generator|maker|model|app|online|free|tool)\b", "", name, flags=re.I)
    base = " ".join(base.split()).strip(" -–—:")
    if channel_id == "viral_effects":
        if "photo" in low or "photobooth" in low:
            return f"{base.lower()} ai photo generator" if base else "viral ai photo template"
        if "dance" in low:
            return f"{base.lower()} ai dance video maker" if base else "ai dance video generator"
        return f"{base.lower()} ai video maker" if base else "viral tiktok ai video generator"
    if channel_id == "ai_day0":
        if "🎬" in modality:
            return f"{name.lower()} video generator"
        if "🖼" in modality:
            return f"{name.lower()} image generator"
        if "🎙" in modality:
            return f"{name.lower()} voice generator"
        return f"{name.lower()} online tool"
    if site_type == "guide" and not name.lower().endswith(("wiki", "guide", "codes")):
        return f"{name.lower()} wiki"
    if site_type == "game" and "game" not in name.lower():
        return f"{name.lower()} online game"
    return f"{base.lower()} online tool" if base and len(base.split()) <= 3 else name.lower()


def enrich_signal(sig: ChannelSignal) -> ChannelSignal:
    """Populate modality, brand_warn, manual_gap, and generic_term if missing."""
    combined = f"{sig.keyword} {sig.evidence_text}".strip()
    if not sig.modality:
        sig.modality, sig.mod_rank = detect_modality(combined, sig.channel, sig.site_type_hint)
    if not sig.brand_warn:
        sig.brand_warn = has_brand_risk(sig.keyword)
    if not sig.manual_gap:
        sig.manual_gap = has_manual_gap(sig.evidence_text)
    if not sig.generic_term:
        sig.generic_term = derive_generic_term(
            sig.keyword, sig.channel, sig.modality, sig.evidence_text, sig.site_type_hint
        )
    if not sig.discovered_at:
        sig.discovered_at = datetime.now(UTC).isoformat()
    return sig


class ChannelRegistry:
    """Registry of pluggable keyword discovery channels."""

    def __init__(self) -> None:
        self._specs: dict[str, ChannelSpec] = {}

    def register(self, spec: ChannelSpec) -> None:
        self._specs[spec.channel_id] = spec

    def get(self, channel_id: str) -> ChannelSpec | None:
        return self._specs.get(channel_id)

    def list_specs(self) -> list[ChannelSpec]:
        return sorted(self._specs.values(), key=lambda s: (s.order, s.channel_id))

    def channel_ids(self) -> list[str]:
        return [s.channel_id for s in self.list_specs()]

    def run_channel(self, channel_id: str, ctx: ChannelContext) -> ChannelResult:
        spec = self._specs.get(channel_id)
        if spec is None:
            return ChannelResult(
                channel_id=channel_id,
                channel_name=channel_id,
                status="error",
                warnings=[f"Unknown channel: {channel_id}"],
            )
        t0 = time.monotonic()
        try:
            res = spec.runner(ctx)
            res.duration_s = round(time.monotonic() - t0, 3)
            for sig in res.signals:
                enrich_signal(sig)
            return res
        except Exception as exc:
            return ChannelResult(
                channel_id=spec.channel_id,
                channel_name=spec.display_name,
                status="error",
                duration_s=round(time.monotonic() - t0, 3),
                warnings=[f"{type(exc).__name__}: {str(exc)[:180]}"],
            )
