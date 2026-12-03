"""Site-type classifier grounded in GeFeiSites "let the keyword decide" methodology."""

from __future__ import annotations

import re
from typing import Literal

from ..models import PageIntent, SerpItem, SerpSnapshot, SiteType

SiteClassification = SiteType | Literal["reject"]

_INTENT_TO_SITE_TYPE: dict[PageIntent, SiteType] = {
    "playable_game": "game",
    "online_tool": "tool",
    "guide_wiki": "guide",
}

_SITE_TYPE_TO_INTENT: dict[SiteType, PageIntent] = {
    "game": "playable_game",
    "tool": "online_tool",
    "guide": "guide_wiki",
}

_APP_DOMAINS = (
    "play.google.com",
    "apps.apple.com",
    "apkpure.com",
    "apkmirror.com",
    "uptodown.com",
    "softonic.com",
    "filehippo.com",
    "malavida.com",
)

_VIDEO_DOMAINS = (
    "youtube.com",
    "youtu.be",
    "tiktok.com",
    "vimeo.com",
    "twitch.tv",
    "bilibili.com",
    "dailymotion.com",
)

_GAME_PORTAL_DOMAINS = (
    "poki.com",
    "crazygames.com",
    "coolmathgames.com",
    "itch.io",
    "kizi.com",
    "friv.com",
    "lagged.com",
    "armorgames.com",
    "newgrounds.com",
    "silvergames.com",
    "hoodamath.com",
    "kongregate.com",
    "kbhgames.com",
)

_GUIDE_DOMAINS = (
    "fandom.com",
    "ign.com",
    "pcgamer.com",
    "gamesradar.com",
    "rockpapershotgun.com",
    "dexerto.com",
    "eurogamer.net",
    "polygon.com",
    "gamerant.com",
    "progameguides.com",
    "beebom.com",
    "wikipedia.org",
    "reddit.com",
    "destructoid.com",
    "sportskeeda.com",
)

_TOOL_DOMAINS = (
    "huggingface.co",
    "replicate.com",
    "tinywow.com",
    "canva.com",
    "remove.bg",
    "iloveimg.com",
    "ilovepdf.com",
    "smallpdf.com",
    "jsonlint.com",
    "regex101.com",
)

_HARD_REJECT_KW_PATTERNS = (
    r"\bmod\s+apk\b",
    r"\bapk\s+download\b",
    r"\bapk\b",
    r"\bipa\s+download\b",
    r"\bcrack(?:ed)?\b",
    r"\bkeygen\b",
    r"\btorrent\b",
    r"\bandroid\s+download\b",
    r"\bios\s+download\b",
)

_NON_WEB_NOISE_PATTERNS = (
    r"\bnews\b",
    r"\bweather\b",
    r"\bforecast\b",
    r"\bcyber\s+monday(?:\s+deals)?\b",
    r"\bblack\s+friday(?:\s+deals)?\b",
    r"\bdeals?\b",
    r"\barresto\b",
    r"\bson\s+in\s+law\b",
    r"\bmta\b",
    r"\biran\b",
    r"\bisrael\b",
    r"\bpublic\s+holidays?\b",
    r"\bmenu\b",
    r"\blogin\b",
    r"\bsign\s+in\b",
    r"\bnear\s+me\b",
    r"\bstock\s+price\b",
    r"\bbreaking\b",
)

_GUIDE_KW_MARKERS = (
    "codes",
    "wiki",
    "tier list",
    "walkthrough",
    "release date",
    "how to",
    "guide",
    "patch notes",
    "build",
    "builds",
    "ending",
    "locations",
    "recipe",
    "recipes",
    "controls guide",
    "explained",
    "tips",
    "cheats",
)

_TOOL_KW_MARKERS = (
    "generator",
    "converter",
    "calculator",
    "checker",
    "preview",
    "maker",
    "editor",
    "formatter",
    "compressor",
    "detector",
    "translator",
    "remover",
    "upscaler",
    "viewer",
    "analyzer",
    "counter",
    "picker",
    "splitter",
    "merger",
    "resizer",
    "enhancer",
    "transcriber",
    "summarizer",
    "planner",
    "online tool",
    "ai tool",
)

_GAME_KW_MARKERS = (
    "game",
    "play online",
    "browser game",
    "unblocked",
    "clicker",
    "idle",
    "puzzle",
    "tycoon",
    "simulator",
    "runner",
    "shooter",
    "arcade",
    "wordle",
    "solitaire",
    "sprunki",
    "incredibox",
    ".io",
    "io game",
)


def _infer_item_intent(item: SerpItem) -> PageIntent:
    """Infer a single SERP item's page intent from explicit tag + URL/title/snippet."""
    if item.detected_intent and item.detected_intent != "unknown":
        return item.detected_intent

    domain = (item.domain or "").lower()
    url = (item.url or "").lower()
    text = f"{item.title} {item.snippet} {url}".lower()

    if any(d in domain for d in _APP_DOMAINS) or re.search(
        r"\b(apk|mod apk|download on google play|app store|install app)\b", text
    ):
        return "download_or_app"

    if any(d in domain for d in _VIDEO_DOMAINS):
        return "video"

    # Guide markers checked before bare game portal/title overlap so guide pages on portals/wikis classify accurately.
    if any(d in domain for d in _GUIDE_DOMAINS) or re.search(
        r"\b(wiki|walkthrough|tier list|codes|release date|how to|guide|patch notes|best build)\b",
        text,
    ):
        return "guide_wiki"

    if any(d in domain for d in _TOOL_DOMAINS) or re.search(
        r"\b(generator|converter|calculator|checker|preview|maker|editor|formatter|compressor|detector|remover|upscaler|online tool)\b",
        text,
    ):
        return "online_tool"

    if any(d in domain for d in _GAME_PORTAL_DOMAINS) or re.search(
        r"\b(play online|play free|browser game|html5|unblocked|play now)\b",
        text,
    ):
        return "playable_game"

    return "unknown"


def _keyword_heuristic_scores(keyword: str) -> dict[SiteType, int]:
    """Compute lightweight keyword intent scores for game, tool, and guide."""
    kw = f" {keyword.lower().strip()} "
    scores: dict[SiteType, int] = {"game": 0, "tool": 0, "guide": 0}

    for marker in _GUIDE_KW_MARKERS:
        if re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", kw):
            scores["guide"] += 3 if marker in ("codes", "wiki", "tier list", "walkthrough", "release date") else 2

    for marker in _TOOL_KW_MARKERS:
        if re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", kw):
            scores["tool"] += 3

    if re.search(r"(?<![a-z0-9])(ai|text to|image to|pdf to|json|svg|png|webp|mp4|csv)(?![a-z0-9])", kw):
        scores["tool"] += 1

    for marker in _GAME_KW_MARKERS:
        if marker == ".io":
            if ".io" in kw:
                scores["game"] += 3
        elif re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", kw):
            scores["game"] += 3 if marker in ("game", "play online", "unblocked", "clicker", "wordle") else 2

    return scores


def _has_hard_reject_keyword(keyword: str) -> str | None:
    kw = keyword.lower().strip()
    for pat in _HARD_REJECT_KW_PATTERNS:
        m = re.search(pat, kw)
        if m:
            return m.group(0)
    return None


def _has_non_web_noise_pattern(keyword: str) -> str | None:
    kw = keyword.lower().strip()
    for pat in _NON_WEB_NOISE_PATTERNS:
        m = re.search(pat, kw)
        if m:
            return m.group(0)
    return None


def classify_site_type(
    keyword: str,
    serp: SerpSnapshot | None = None,
    hint: SiteType | None = None,
) -> tuple[SiteClassification, PageIntent, list[str]]:
    """Classify a keyword into game / tool / guide / reject from SERP + keyword heuristics."""
    reasons: list[str] = []
    kw_clean = keyword.strip()
    hard_neg = _has_hard_reject_keyword(kw_clean)

    serp_usable = (
        serp is not None
        and (serp.provider or "").lower() not in ("", "none", "unconfigured")
        and bool(serp.items)
    )

    if serp_usable and serp is not None:
        top_items = serp.items[:10]
        counts: dict[PageIntent, float] = {
            "playable_game": 0.0,
            "online_tool": 0.0,
            "guide_wiki": 0.0,
            "download_or_app": 0.0,
            "video": 0.0,
            "mixed": 0.0,
            "unknown": 0.0,
        }
        raw_counts: dict[PageIntent, int] = {k: 0 for k in counts}

        for idx, item in enumerate(top_items):
            intent = _infer_item_intent(item)
            raw_counts[intent] += 1
            # Slight weight boost for top-3 positions so above-the-fold SERP intent counts more.
            weight = 1.3 if idx < 3 else 1.0
            counts[intent] += weight

        web_raw = raw_counts["playable_game"] + raw_counts["online_tool"] + raw_counts["guide_wiki"]
        non_web_raw = raw_counts["download_or_app"] + raw_counts["video"]
        total_items = len(top_items)

        reasons.append(
            "SERP top-"
            f"{total_items} breakdown: playable_game={raw_counts['playable_game']}, "
            f"online_tool={raw_counts['online_tool']}, guide_wiki={raw_counts['guide_wiki']}, "
            f"download_or_app={raw_counts['download_or_app']}, video={raw_counts['video']}"
        )

        # Reject when SERP is dominated by app stores / downloads / videos with negligible web opportunity.
        if (non_web_raw >= max(4, int(total_items * 0.5)) and web_raw == 0) or (
            non_web_raw >= max(6, int(total_items * 0.7)) and web_raw <= 1
        ):
            dom_non_web: PageIntent = (
                "download_or_app"
                if counts["download_or_app"] >= counts["video"]
                else "video"
            )
            reasons.append(
                f"Rejected: SERP dominated by {dom_non_web} ({non_web_raw}/{total_items}) with no viable web site presence"
            )
            return ("reject", dom_non_web, reasons)

        if hard_neg and web_raw < 3:
            reasons.append(
                f"Rejected: keyword contains '{hard_neg}' and lacks strong web playable/tool/guide SERP"
            )
            return ("reject", "download_or_app", reasons)

        web_scores: list[tuple[SiteType, PageIntent, float]] = [
            ("game", "playable_game", counts["playable_game"]),
            ("tool", "online_tool", counts["online_tool"]),
            ("guide", "guide_wiki", counts["guide_wiki"]),
        ]
        web_scores.sort(key=lambda x: x[2], reverse=True)
        best_type, best_intent, best_score = web_scores[0]
        second_type, _, second_score = web_scores[1]

        if best_score > 0:
            # Break close ties using keyword heuristics and hint.
            if abs(best_score - second_score) <= 1.0 and second_score > 0:
                kw_scores = _keyword_heuristic_scores(kw_clean)
                best_kw = kw_scores[best_type]
                second_kw = kw_scores[second_type]
                if second_kw > best_kw or (second_kw == best_kw and hint == second_type):
                    best_type = second_type
                    best_intent = _SITE_TYPE_TO_INTENT[second_type]
                resolved_intent: PageIntent = "mixed" if raw_counts[best_intent] < 4 else best_intent
                reasons.append(
                    f"SERP split between web intents; selected '{best_type}' via keyword/hint tie-break"
                )
                return (best_type, resolved_intent, reasons)

            reasons.append(f"SERP signals favor '{best_type}' ({best_intent})")
            return (best_type, best_intent, reasons)

        # All SERP items were unknown/mixed -> fall through to keyword heuristics + hint.
        reasons.append("SERP intents inconclusive; falling back to keyword heuristics and hint")

    # Fallback path: no usable SERP or inconclusive SERP.
    if not kw_clean:
        reasons.append("No web game/tool/guide intent signals detected")
        return ("reject", "unknown", reasons)

    if hard_neg:
        reasons.append(f"Rejected: negative download/piracy intent '{hard_neg}' in keyword")
        return ("reject", "download_or_app", reasons)

    if hint is None:
        if re.fullmatch(r"\d+(?:[.,\s-]\d+)*", kw_clean):
            reasons.append("Rejected: pure numeric query has no standalone web site intent")
            return ("reject", "unknown", reasons)
        if len(kw_clean.split()) > 7:
            reasons.append("Rejected: query exceeds 7 words (news headline or sentence noise)")
            return ("reject", "unknown", reasons)

    kw_scores = _keyword_heuristic_scores(kw_clean)
    ranked = sorted(kw_scores.items(), key=lambda kv: kv[1], reverse=True)
    top_type, top_val = ranked[0]
    second_type, second_val = ranked[1]

    if top_val > 0:
        if top_val == second_val and hint in (top_type, second_type):
            chosen: SiteType = hint  # type: ignore[assignment]
            reasons.append(f"Keyword heuristics tied; resolved to hint '{chosen}'")
        else:
            chosen = top_type
            reasons.append(f"Classified via keyword heuristics as '{chosen}' (score={top_val})")
        return (chosen, _SITE_TYPE_TO_INTENT[chosen], reasons)

    if hint is not None:
        reasons.append(f"No SERP or strong keyword markers; using caller hint '{hint}'")
        return (hint, _SITE_TYPE_TO_INTENT[hint], reasons)

    noise_hit = _has_non_web_noise_pattern(kw_clean)
    if noise_hit:
        reasons.append(
            f"Rejected: non-web news/local/noise indicator '{noise_hit}' without game/tool/guide signals"
        )
        return ("reject", "unknown", reasons)

    reasons.append("No web game/tool/guide intent signals detected")
    return ("reject", "unknown", reasons)
