"""Query expansion utilities: core keyword extraction, small expressions (A B / A B C), FAQ, and inner pages."""

from __future__ import annotations

import re

from ..models import SiteType

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "what",
        "with",
    }
)

_NEGATIVE_SUBSTRINGS = (
    "apk",
    "mod apk",
    "crack",
    "keygen",
    "torrent",
    "pirat",
    "hack script",
    "aimbot",
)

# Noise tokens/phrases stripped during core keyword extraction (only when non-empty core remains).
_NOISE_PHRASE_PATTERNS = (
    r"\bfree\s+online\b",
    r"\bonline\s+free\b",
    r"\bfor\s+free\b",
    r"\bno\s+download\b",
    r"\bunblocked\b",
    r"\bfull\s+version\b",
    r"\blatest\s+version\b",
    r"\bnew\s+version\b",
    r"\bmod\s+apk\b",
    r"\bapk\s+download\b",
    r"\bdownload\b",
    r"\bversion\s*\d+(?:\.\d+)*\b",
    r"\bv\d+(?:\.\d+)+\b",
    r"\b202[3-9]\b",
)

_TRAILING_NOISE_WORDS = frozenset({"free", "online", "pc", "mobile", "hd"})

_SMALL_EXPR_TEMPLATES: dict[SiteType, tuple[str, ...]] = {
    "game": (
        "{k} online",
        "{k} free",
        "{k} unblocked",
        "{k} no download",
        "{k} multiplayer",
        "{k} for kids",
        "{k} browser game",
        "{k} controls",
    ),
    "tool": (
        "{k} online",
        "{k} free",
        "{k} no watermark",
        "{k} no signup",
        "{k} for beginners",
        "{k} batch",
        "{k} high quality",
        "{k} fast",
    ),
    "guide": (
        "{k} codes",
        "{k} tier list",
        "{k} wiki",
        "{k} walkthrough",
        "{k} best build",
        "{k} release date",
        "{k} beginner guide",
        "{k} tips",
    ),
}

_CANONICAL_QUESTIONS: dict[SiteType, tuple[str, ...]] = {
    "game": (
        "How do you play {k}?",
        "Is {k} free to play online without downloading?",
        "What are the best tips and controls for {k}?",
        "Can you play {k} on mobile, Chromebook, and desktop browsers?",
    ),
    "tool": (
        "How does {k} work?",
        "Is {k} free to use without sign-up?",
        "What input formats and outputs does {k} support?",
        "Are uploaded files or prompts kept private when using {k}?",
    ),
    "guide": (
        "What are the latest working {k} updates and details?",
        "How do beginners get started with {k} step by step?",
        "What is the best strategy, build, or tier setup for {k}?",
        "How often is this {k} guide verified and updated?",
    ),
}

_INNER_PAGE_TEMPLATES: dict[SiteType, tuple[str, ...]] = {
    "game": (
        "{k} controls and gameplay mechanics",
        "{k} tips and high score guide",
        "{k} levels, modes, and characters",
        "{k} frequently asked questions",
        "{k} updates and changelog",
    ),
    "tool": (
        "{k} examples and ready-to-use templates",
        "{k} supported formats and limits",
        "{k} batch and advanced workflow",
        "{k} troubleshooting and FAQ",
        "{k} comparison and best practices",
    ),
    "guide": (
        "{k} active codes list",
        "{k} tier list and rankings",
        "{k} beginner walkthrough",
        "{k} best builds and setups",
        "{k} patch notes and update history",
    ),
}


def _normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" \t\r\n-_:,;|/\\")


def _is_negative_phrase(text: str) -> bool:
    low = text.lower()
    return any(neg in low for neg in _NEGATIVE_SUBSTRINGS)


def _dedupe_preserve_order(items: list[str], limit: int | None = None) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        cleaned = _normalize_spaces(raw)
        if not cleaned:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(cleaned)
        if limit is not None and len(result) >= limit:
            break
    return result


def extract_core_keyword(raw_keyword: str) -> str:
    """Strip noisy modifiers (e.g. 'unblocked', 'free online', version tags) and normalize."""
    cleaned = _normalize_spaces(raw_keyword.lower())
    if not cleaned:
        return ""

    candidate = cleaned
    for pat in _NOISE_PHRASE_PATTERNS:
        candidate = re.sub(pat, " ", candidate, flags=re.IGNORECASE)
    candidate = _normalize_spaces(candidate)

    tokens = candidate.split()
    while len(tokens) > 1 and tokens[-1] in _TRAILING_NOISE_WORDS:
        tokens.pop()
    while len(tokens) > 1 and tokens[0] in {"free", "online"}:
        tokens.pop(0)

    result = _normalize_spaces(" ".join(tokens))
    return result or cleaned


def _contains_core_phrase(expr: str, core_lower: str) -> bool:
    """Check whether expr contains core_lower as a whole-word/phrase match."""
    if not core_lower:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(core_lower)}(?![a-z0-9])"
    return bool(re.search(pattern, expr.lower()))


def generate_small_expressions(
    core_keyword: str,
    site_type: SiteType,
    autocomplete: list[str] | None = None,
    related: list[str] | None = None,
) -> list[str]:
    """Generate GeFei 'small expressions' (A B / A B C) containing the core keyword."""
    core = extract_core_keyword(core_keyword)
    if not core:
        return []
    core_lower = core.lower()
    core_tokens = set(core_lower.split())

    candidates: list[str] = []

    # 1. Real search suggestions first (autocomplete + related_searches) that keep core_keyword intact.
    for pool in (autocomplete or (), related or ()):
        for item in pool:
            norm = _normalize_spaces(item.lower())
            if not norm or norm == core_lower:
                continue
            if _is_negative_phrase(norm):
                continue
            if not _contains_core_phrase(norm, core_lower):
                continue
            # Keep focused 2-6 word expressions (A B / A B C style).
            extra_words = len(norm.split()) - len(core_tokens)
            if 1 <= extra_words <= 4:
                candidates.append(norm)

    # 2. Site-type small expression templates, skipping redundant qualifiers already in core_keyword.
    for template in _SMALL_EXPR_TEMPLATES.get(site_type, ()):
        rendered = _normalize_spaces(template.format(k=core_lower))
        added_words = [w for w in rendered.split() if w not in core_tokens]
        if not added_words:
            continue
        # Avoid awkward overlap such as "... codes tips" when core already ends in "codes".
        qualifier = rendered.replace(core_lower, "").strip()
        if qualifier and all(tok in core_tokens for tok in qualifier.split()):
            continue
        candidates.append(rendered)

    return _dedupe_preserve_order(candidates, limit=12)


def generate_user_questions(
    keyword: str,
    site_type: SiteType,
    paa: list[str] | None = None,
) -> list[str]:
    """Build visitor questions for homepage copy and FAQPage schema from PAA + site templates."""
    clean_kw = _normalize_spaces(keyword)
    if not clean_kw:
        return []

    questions: list[str] = []
    for q in paa or ():
        norm_q = _normalize_spaces(q)
        if not norm_q or _is_negative_phrase(norm_q):
            continue
        if not norm_q.endswith("?"):
            norm_q = f"{norm_q}?"
        questions.append(norm_q)

    for tmpl in _CANONICAL_QUESTIONS.get(site_type, ()):
        questions.append(tmpl.format(k=clean_kw))

    return _dedupe_preserve_order(questions, limit=8)


def _is_on_topic(candidate: str, core_lower: str, core_sig_tokens: set[str]) -> bool:
    """Verify a related/rising term stays strictly on-topic for the core keyword."""
    low = candidate.lower()
    if _is_negative_phrase(low):
        return False
    if _contains_core_phrase(low, core_lower):
        return True
    if not core_sig_tokens:
        return False
    cand_tokens = {t for t in re.findall(r"[a-z0-9]+", low) if t not in _STOPWORDS}
    overlap = core_sig_tokens & cand_tokens
    # Require majority of core significant tokens (at least 1 if single-token core).
    needed = max(1, (len(core_sig_tokens) + 1) // 2)
    return len(overlap) >= needed and len(cand_tokens) <= len(core_sig_tokens) + 5


def suggest_inner_pages(
    core_keyword: str,
    site_type: SiteType,
    related: list[str] | None = None,
    rising: list[str] | None = None,
) -> list[str]:
    """Suggest strictly on-topic long-tail inner pages for the site cluster."""
    core = extract_core_keyword(core_keyword)
    if not core:
        return []
    core_lower = core.lower()
    core_sig_tokens = {
        t for t in re.findall(r"[a-z0-9]+", core_lower) if t not in _STOPWORDS
    }

    ideas: list[str] = []
    for pool in (rising or (), related or ()):
        for term in pool:
            norm = _normalize_spaces(term.lower())
            if not norm or norm == core_lower:
                continue
            if _is_on_topic(norm, core_lower, core_sig_tokens):
                ideas.append(norm)

    for tmpl in _INNER_PAGE_TEMPLATES.get(site_type, ()):
        ideas.append(tmpl.format(k=core_lower))

    return _dedupe_preserve_order(ideas, limit=10)


_COMPOUND_SUFFIXES = (
    "bound",
    "craft",
    "game",
    "games",
    "maker",
    "tool",
    "tools",
    "hub",
    "wiki",
    "box",
    "dash",
    "jump",
    "run",
    "blast",
    "land",
    "scape",
    "forge",
    "flow",
    "pad",
    "lab",
    "gen",
    "kit",
    "pro",
    "helper",
    "finder",
    "checker",
    "viewer",
    "editor",
    "builder",
    "trainer",
    "planner",
    "tracker",
    "solver",
    "calc",
)

_COMPOUND_PREFIXES = (
    "play",
    "auto",
    "super",
    "mega",
    "mini",
    "hyper",
    "cyber",
    "pixel",
    "retro",
    "slot",
    "free",
    "quick",
    "fast",
    "smart",
)

_MULTILINGUAL_MARKETS: tuple[tuple[str, str, str], ...] = (
    (
        "es",
        "Spanish (ES / LATAM)",
        "Check local Google Trends & SERP in Spain/Mexico/LATAM; research native Spanish phrasing for '{k}' ({site_type}) instead of machine-translating English once geo traffic is confirmed.",
    ),
    (
        "pt",
        "Portuguese (Brazil / PT)",
        "Inspect Brazilian search intent & autocomplete for '{k}' ({site_type}); use natural Portuguese terminology verified via local SERP rather than literal translation.",
    ),
    (
        "fr",
        "French (FR / CA)",
        "Research native French query patterns and competitor TDH for '{k}' ({site_type}) in France/Quebec before localizing UI and landing copy.",
    ),
    (
        "de",
        "German (DACH)",
        "Verify native German compound nouns and high-RPM DACH search intent for '{k}' ({site_type}) via local Google SERP instead of direct English translation.",
    ),
    (
        "ja",
        "Japanese (JP)",
        "Check Japanese katakana/kanji search habits on Google JP / Yahoo JP for '{k}' ({site_type}) once geo analytics confirm traction; never machine-translate English copy.",
    ),
)


def _split_compound_word(word: str) -> list[tuple[str, str]]:
    """Split an alphanumeric compound token at plausible prefix/suffix boundaries."""
    splits: list[tuple[str, str]] = []
    if len(word) < 6 or not word.isalpha():
        return splits
    for suffix in _COMPOUND_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            splits.append((word[: -len(suffix)], suffix))
    for prefix in _COMPOUND_PREFIXES:
        if word.startswith(prefix) and len(word) - len(prefix) >= 3:
            splits.append((prefix, word[len(prefix) :]))
    return splits


def generate_typo_variants(core_keyword: str, max_variants: int = 8) -> list[str]:
    """Generate realistic search typo, spacing, and hyphen variants from a core keyword."""
    if max_variants <= 0:
        return []
    cleaned = _normalize_spaces(core_keyword.lower())
    if not cleaned:
        return []

    tokens = [t for t in re.findall(r"[a-z0-9]+", cleaned) if t]
    if not tokens:
        return []

    variants: list[str] = []

    # 1. Spacing / hyphen swaps
    if len(tokens) >= 2:
        joined = "".join(tokens)
        hyphenated = "-".join(tokens)
        spaced = " ".join(tokens)
        variants.extend([joined, hyphenated, spaced])
        if len(tokens) >= 3:
            variants.append(f"{tokens[0]}{tokens[1]} {' '.join(tokens[2:])}")
            variants.append(f"{tokens[0]} {''.join(tokens[1:])}")
    elif len(tokens) == 1:
        for left, right in _split_compound_word(tokens[0]):
            variants.append(f"{left} {right}")
            variants.append(f"{left}-{right}")

    # 2. Dropped double letters (e.g. "letter" -> "leter")
    for idx, tok in enumerate(tokens):
        for pos in range(len(tok) - 1):
            if tok[pos] == tok[pos + 1] and tok[pos].isalpha():
                mutated = tok[:pos] + tok[pos + 1 :]
                if len(mutated) >= 3:
                    new_tokens = list(tokens)
                    new_tokens[idx] = mutated
                    variants.append(" ".join(new_tokens))
                break

    # 3. Single adjacent interior character swap on primary word >= 5 chars
    alpha_indices = [i for i, t in enumerate(tokens) if t.isalpha() and len(t) >= 5]
    if alpha_indices:
        primary_idx = max(alpha_indices, key=lambda i: len(tokens[i]))
        primary = tokens[primary_idx]
        swap_positions = [len(primary) // 2, 1]
        for pos in swap_positions:
            if 1 <= pos < len(primary) - 1 and primary[pos] != primary[pos + 1]:
                swapped = primary[:pos] + primary[pos + 1] + primary[pos] + primary[pos + 2 :]
                new_tokens = list(tokens)
                new_tokens[primary_idx] = swapped
                variants.append(" ".join(new_tokens))

    # 4. Dropped silent vowel / common suffix variation
    for idx, tok in enumerate(tokens):
        if not tok.isalpha() or len(tok) < 5:
            continue
        if tok.endswith("e") and tok[-2] not in "aeiouy" and tok[-2] != "l":
            new_tokens = list(tokens)
            new_tokens[idx] = tok[:-1]
            variants.append(" ".join(new_tokens))
        elif tok.endswith("er") and len(tok) >= 6:
            new_tokens = list(tokens)
            new_tokens[idx] = tok[:-2] + "or"
            variants.append(" ".join(new_tokens))
        elif tok.endswith("or") and len(tok) >= 6:
            new_tokens = list(tokens)
            new_tokens[idx] = tok[:-2] + "er"
            variants.append(" ".join(new_tokens))
        elif len(tok) >= 6:
            for pos in range(2, len(tok) - 2):
                if tok[pos] in "aeiou" and tok[pos - 1] not in "aeiou" and tok[pos + 1] not in "aeiou":
                    new_tokens = list(tokens)
                    new_tokens[idx] = tok[:pos] + tok[pos + 1 :]
                    variants.append(" ".join(new_tokens))
                    break

    filtered: list[str] = []
    seen: set[str] = {cleaned}
    for cand in variants:
        norm = _normalize_spaces(cand.lower())
        if not norm or norm in seen:
            continue
        if len(norm.replace(" ", "").replace("-", "")) < 3:
            continue
        seen.add(norm)
        filtered.append(norm)
        if len(filtered) >= max_variants:
            break
    return filtered


def generate_multilingual_angles(
    core_keyword: str,
    site_type: SiteType,
) -> list[dict[str, str]]:
    """Return 5 structured non-English market angles reminding to research native local queries."""
    core = extract_core_keyword(core_keyword) or _normalize_spaces(core_keyword.lower()) or "target keyword"
    angles: list[dict[str, str]] = []
    for lang, market, note_tmpl in _MULTILINGUAL_MARKETS:
        angles.append(
            {
                "lang": lang,
                "market": market,
                "note": note_tmpl.format(k=core, site_type=site_type),
            }
        )
    return angles
