#!/usr/bin/env python3
"""LLM-Wiki lexical & topic overlap detector to prevent duplicate accumulation."""
import argparse
import pathlib
import re
import sys


def tokenize(text: str) -> set[str]:
    text = text.lower()
    # English words + Chinese character bigrams
    words = set(re.findall(r"[a-z0-9][a-z0-9._-]{1,}", text))
    cjk_chunks = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    for chunk in cjk_chunks:
        for i in range(len(chunk) - 1):
            words.add(chunk[i : i + 2])
    return words


def extract_title(text: str, fallback: str) -> str:
    m = re.search(r"^title:\s*(.+)$", text[:800], re.M)
    if m:
        return m.group(1).strip().strip("'\"")
    m = re.search(r"^#\s+(.+)$", text[:1200], re.M)
    if m:
        return m.group(1).strip()
    return fallback


def main():
    parser = argparse.ArgumentParser(description="Check Bai LLM-Wiki for overlapping/duplicate pages.")
    parser.add_argument("--repo", required=True, help="Path to local Bai repository")
    parser.add_argument("--title", default="", help="Candidate title")
    parser.add_argument("--text", default="", help="Candidate summary or key text")
    parser.add_argument("--top", type=int, default=8, help="Number of top candidates to show")
    args = parser.parse_args()

    repo = pathlib.Path(args.repo)
    if not repo.exists():
        print(f"Repo not found: {repo}", file=sys.stderr)
        sys.exit(2)

    q_title_toks = tokenize(args.title)
    q_all_toks = tokenize(args.title + " " + args.text)
    if not q_all_toks:
        print("Empty query tokens; provide --title or --text", file=sys.stderr)
        sys.exit(2)

    skip_prefixes = ("02-ai-craft/skills/", ".git/", "manifests/")
    skip_names = {"README.md", "TREE.md", "WIKI_INDEX.md", "PENDING.md"}

    scored = []
    for md in sorted(repo.rglob("*.md")):
        rel = md.relative_to(repo).as_posix()
        if any(rel.startswith(p) for p in skip_prefixes):
            continue
        if md.name in skip_names:
            continue
        raw = md.read_text(encoding="utf-8", errors="ignore")
        title = extract_title(raw, md.stem)
        doc_title_toks = tokenize(title + " " + rel)
        doc_body_toks = tokenize(raw[:6000])

        title_overlap = len(q_title_toks & doc_title_toks) / max(len(q_title_toks), 1) if q_title_toks else 0.0
        body_overlap = len(q_all_toks & doc_body_toks) / max(len(q_all_toks), 1)
        score = round(0.45 * title_overlap + 0.55 * body_overlap, 3)
        if score >= 0.12:
            scored.append((score, rel, title, len(q_all_toks & doc_body_toks)))

    scored.sort(reverse=True)
    if not scored:
        print("RECOMMENDATION: LIKELY_NEW (no overlapping wiki pages >= 0.12)")
        return

    top_score = scored[0][0]
    if top_score >= 0.50:
        rec = "STRONG_OVERLAP -> Inspect top page(s): likely SKIP or MERGE into existing page!"
    elif top_score >= 0.25:
        rec = "MODERATE_OVERLAP -> Read top page(s) before creating; consider MERGE or cross-ref."
    else:
        rec = "LOW_OVERLAP -> Likely CREATE new page (add cross-refs if relevant)."

    print(f"RECOMMENDATION: {rec}")
    print("\nTop candidate existing pages:")
    for score, rel, title, hits in scored[: args.top]:
        print(f"  - [{score:.3f}] (hits={hits}) {rel}  |  {title}")


if __name__ == "__main__":
    main()
