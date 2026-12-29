#!/usr/bin/env python3
"""Security & PII sanitization scanner for baiqwe/Bai before git commit/push."""
import argparse
import pathlib
import re
import sys

PATTERNS = [
    ("personal_email", r"mrwhiteqq@163\.com"),
    ("telegram_chat_id", r"\b5037614758\b"),
    ("google_sheet_id", r"<GOOGLE_SHEET_ID>"),
    ("private_tunnel_domain", r"worldcuptool\.com"),
    ("v2ex_username", r"\bfanqie1111\b"),
    ("v2ex_session_cookie", r'PB3_SESSION\s+"2\|'),
    ("v2ex_auth_cookie", r'\bA2\s+"2\|'),
    ("openai_or_api_sk_key", r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    ("github_token", r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    ("private_key_block", r"BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY"),
    ("aws_access_key", r"\bAKIA[0-9A-Z]{16}\b"),
    ("telegram_bot_token", r"\b\d{9,10}:AA[A-Za-z0-9_-]{30,}\b"),
    ("google_api_key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("bearer_secret", r"Bearer\s+(?!eyJhbGciOiJIUzI1NiJ9\.test\.|AAAAAAAAAAAAAAAAAAAAANRILg|<)[A-Za-z0-9._-]{25,}"),
]

# Known harmless dummy examples in third-party skill documentation
ALLOWLIST_SUBSTRINGS = [
    "7823456789:AAF-xxxxxxxxxxxxxxxxxxxxxxxxx",
    "sk-ant-xxxxxxxx",
    "sk-xxxxxxxx",
    "<REDACTED",
    "<GOOGLE_SHEET_ID>",  # placeholder, not a real ID
]


def main():
    parser = argparse.ArgumentParser(description="Scan repository for secrets or personal PII.")
    parser.add_argument("--repo", required=True, help="Path to local Bai repository")
    args = parser.parse_args()

    repo = pathlib.Path(args.repo)
    hits = []
    for p in sorted(repo.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        # Skip binary files by extension
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".woff", ".woff2"}:
            continue
        # Never allow raw .env or private key files
        if p.name == ".env" or p.suffix.lower() in {".pem", ".key"}:
            hits.append(("forbidden_secret_file", str(p.relative_to(repo)), p.name))
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for label, pat in PATTERNS:
            for m in re.finditer(pat, txt):
                matched = m.group(0)
                if any(allow in matched for allow in ALLOWLIST_SUBSTRINGS):
                    continue
                hits.append((label, str(p.relative_to(repo)), matched[:50]))

    if hits:
        print(f"FAIL: Found {len(hits)} potential sensitive leak(s):")
        for label, rel, snippet in hits[:50]:
            print(f"  - [{label}] {rel}: {snippet}")
        sys.exit(1)

    print("PASS: Zero sensitive leaks detected.")


if __name__ == "__main__":
    main()
