---
name: github
description: "Complete GitHub operations: authentication, code review, issues, PRs, repo management, releases, CI/CD."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [GitHub, pull-requests, issues, code-review, repos, CI, auth]
    category: github
---

# GitHub Operations

Class-level umbrella for all GitHub interactions via `gh` CLI, `git`, and `curl` + REST API. Every section shows `gh` first, then the `git`+`curl` fallback for machines without `gh`.

**Since these operations are independent, use the table of contents below to jump to the relevant section. Do NOT load this skill and run all sections — load the section you need.**

## Table of Contents

1. [Shared Auth & Setup](#1-shared-auth--setup)
2. [Authentication (dedicated setup)](#2-authentication-dedicated-setup)
3. [Code Review](#3-code-review)
4. [Issues Management](#4-issues-management)
5. [PR Workflow](#5-pr-workflow)
6. [Repository Management](#6-repository-management)
7. [CI/CD — GitHub Actions](#7-cicd--github-actions)

---

## 1. Shared Auth & Setup

This section is used by ALL other sections below. Run it once at the start of any GitHub task.

### Quick Auth Detection

```bash
# Determine which method to use throughout this workflow
if command -v gh &>/dev/null && gh auth status &>/dev/null; then
else
  # Ensure we have a token for API calls
  if [ -z "$GITHUB_TOKEN" ]; then
    elif grep -q "github.com" ~/.git-credentials 2>/dev/null; then
    fi
  fi
fi
echo "Using: $AUTH"
```

### Extracting Owner/Repo

```bash
echo "Owner: $OWNER, Repo: $REPO"
```

### Getting Your Username

```bash
if [ "$AUTH" = "gh" ]; then
else
fi
```

---

## 2. Authentication (dedicated setup)

When a user asks to set up GitHub auth (not just detect it), use this section. Covers two paths: HTTPS tokens and SSH keys.

### Detection Flow
```bash
git --version
gh --version 2>/dev/null || echo "gh not installed"
gh auth status 2>/dev/null || echo "gh not authenticated"
```

### Method A: HTTPS with Personal Access Token
2. Configure git to store it:
```bash
git config --global credential.helper store
git config --global user.name "Their Name"
git config --global user.email "their-email@example.com"
```
3. Test: `git ls-remote https://github.com/<user>/<any-repo>.git` (enter token as password)

### Method B: SSH Key
```bash
ssh-keygen -t ed25519 -C "email@example.com" -f ~/.ssh/id_ed25519 -N ""
cat ~/.ssh/id_ed25519.pub
```
User adds key at https://github.com/settings/keys. Then:
```bash
git config --global url."git@github.com:".insteadOf "https://github.com/"
ssh -T git@github.com
```

### Method C: gh CLI Auth
```bash
echo "<TOKEN>" | gh auth login --with-token
gh auth setup-git
gh auth status
```

### Troubleshooting
| Problem | Fix |
|---------|-----|
| `git push` asks for password | Use personal access token, not GitHub password |
| `remote: Permission denied` | Token lacks `repo` scope |
| `ssh: connection refused` | Add `Host github.com` with `Port 443` in `~/.ssh/config` |

---

## 3. Code Review

Review local changes or open PRs. All git operations work without `gh`.

### 3a. Review Local Changes (Pre-Push)
```bash
git diff main...HEAD --stat     # scope
git diff main...HEAD            # full diff
git log main..HEAD --oneline    # commits
git diff main...HEAD -- src/auth/login.py  # file-by-file
```

**Check for issues:**
```bash
git diff main...HEAD | grep -n "print(\|console\.log\|TODO\|FIXME\|debugger"
git diff main...HEAD --stat | sort -t'|' -k2 -rn | head -10
git diff main...HEAD | grep -n "<<<<<<\|>>>>>>\|======="
```

**Review output format:** Critical → Warnings → Suggestions → Looks Good.

### 3b. Review an Open PR

```bash
# With gh
gh pr view 123
gh pr diff 123

# With curl
  https://api.github.com/repos/$OWNER/$REPO/pulls/$PR_NUMBER/files \
  | python3 -c "import sys, json; [print(f\"{f['status']:10} +{f['additions']:-4} -{f['deletions']:-4}  {f['filename']}\") for f in json.load(sys.stdin)]"
```

Check out locally:
```bash
git fetch origin pull/123/head:pr-123 && git checkout pr-123
gh pr checkout 123  # shortcut
```

### 3c. Leave Comments

```bash
# General comment
gh pr comment 123 --body "Looks good overall."

# Formal review
gh pr review 123 --approve --body "LGTM!"
gh pr review 123 --request-changes --body "See inline comments."
```

Inline (line-level) review comments go through the reviews API with a `comments` array — `gh pr review` has no inline flag:

```bash
# gh api (simplest)
gh api repos/$OWNER/$REPO/pulls/123/reviews \
  -f event=COMMENT -f body="A few nits" \
  -f 'comments[][path]=src/auth/login.py' -f 'comments[][line]=42' -f 'comments[][body]=Prefer constant-time compare here'

# raw curl equivalent
  https://api.github.com/repos/$OWNER/$REPO/pulls/123/reviews \
  -d '{"event":"REQUEST_CHANGES","body":"See inline notes","comments":[{"path":"src/auth/login.py","line":42,"body":"Prefer constant-time compare here"}]}'
```

`event` is `APPROVE`, `REQUEST_CHANGES`, or `COMMENT`. For the general REST patterns behind these calls, see `references/github-api-cheatsheet.md`. To format the review body itself, see `references/review-output-template.md`.

### Review Checklist
**Correctness** — edge cases, error paths. **Security** — no hardcoded secrets, SQL injection, XSS. **Code Quality** — naming, DRY, single responsibility. **Testing** — happy path + edge cases. **Documentation** — public APIs documented.

---

## 4. Issues Management

Create, search, triage, and manage issues.

### View / List Issues
```bash
# With gh
gh issue list
gh issue list --state open --label "bug"
gh issue view 42

# With curl
  "https://api.github.com/repos/$OWNER/$REPO/issues?…" \
  | python3 -c "import sys, json; [print(f\"#{i['number']}  {i['title']}\") for i in json.load(sys.stdin) if 'pull_request' not in i]"
```

### Create Issue
```bash
gh issue create --title "Login redirect ignores ?next=" --body "## Description..." --label "bug,backend" --assignee username
```

See `templates/bug-report.md` and `templates/feature-request.md` (moved from the old `github-issues` skill).

### Manage Labels / Assignees / Comments
```bash
gh issue edit 42 --add-label "priority:high"
gh issue edit 42 --add-assignee @me
gh issue comment 42 --body "Working on a fix."
gh issue close 42
```

### Quick Reference
| Action | gh | curl endpoint |
|--------|-----|--------------|
| List | `gh issue list` | `GET /repos/{o}/{r}/issues` |
| View | `gh issue view N` | `GET /repos/{o}/{r}/issues/N` |
| Create | `gh issue create ...` | `POST /repos/{o}/{r}/issues` |
| Add labels | `gh issue edit N --add-label ...` | `POST /repos/{o}/{r}/issues/N/labels` |
| Assign | `gh issue edit N --add-assignee ...` | `POST /repos/{o}/{r}/issues/N/assignees` |
| Comment | `gh issue comment N --body ...` | `POST /repos/{o}/{r}/issues/N/comments` |
| Close | `gh issue close N` | `PATCH /repos/{o}/{r}/issues/N` |

---

## 5. PR Workflow

Complete lifecycle: branch → commit → push → PR → CI → merge.

### Branch and Commit
```bash
git checkout main && git pull origin main
git checkout -b feat/description
# (make changes, write_file, patch, etc.)
git add -A && git commit -m "feat: description"
```

Commit message format: `type(scope): description` — types: feat, fix, refactor, docs, test, ci, chore, perf.

### Push and Create PR
```bash
git push -u origin HEAD

# With gh
gh pr create --title "feat: ..." --body "## Summary..." --label enhancement

# With curl
  https://api.github.com/repos/$OWNER/$REPO/pulls \
  -d "{\"title\": \"feat: ...\", \"head\": \"$BRANCH\", \"base\": \"main\"}"
```

### Monitor CI
```bash
gh pr checks
gh pr checks --watch          # poll until done

# With curl
  https://api.github.com/repos/$OWNER/$REPO/commits/$SHA/check-runs \
  | python3 -c "import sys,json; [print(f\"  {cr['name']}: {cr['conclusion'] or 'pending'}\") for cr in json.load(sys.stdin)['check_runs']]"
```

### Auto-Fix CI Loop
1. Check CI → identify failures
2. Read failed logs: `gh run view <RUN_ID> --log-failed`
3. Fix code with `patch`/`write_file`
4. `git add . && git commit -m "fix: ..." && git push`
5. Wait for CI → re-check. Repeat up to 3 attempts.

### Merge
```bash
gh pr merge --squash --delete-branch

# With curl
  https://api.github.com/repos/$OWNER/$REPO/pulls/$PR_NUMBER/merge \
  -d "{\"merge_method\": \"squash\", \"commit_title\": \"feat: ... (#$PR_NUMBER)\"}"
git checkout main && git pull origin main
```

See `references/conventional-commits.md` and `templates/pr-body-feature.md`, `templates/pr-body-bugfix.md` (moved from old `github-pr-workflow` skill).

---

## 6. Repository Management

Create, clone, fork, configure repos, manage releases and secrets.

### Clone
```bash
git clone https://github.com/owner/repo-name.git
gh repo clone owner/repo-name
```

### Create Repo
```bash
gh repo create my-new-project --public --clone
  https://api.github.com/user/repos -d '{"name": "my-new-project"}'
```

### Fork
```bash
gh repo fork owner/repo-name --clone
```

### Releases
```bash
gh release create v1.0.0 --title "v1.0.0" --generate-notes
```

```bash
gh secret set API_KEY --body "your-secret-value"
```

### Branch Protection
```bash
  https://api.github.com/repos/$OWNER/$REPO/branches/main/protection \
  -d '{"required_status_checks": {"strict": true, "contexts": ["ci/test"]}, "required_pull_request_reviews": {"required_approving_review_count": 1}}'
```

### Gists
```bash
gh gist create script.py --public --desc "Useful script"
```

---

## 7. CI/CD — GitHub Actions

Manage workflows and runs.

```bash
gh workflow list
gh run list --limit 10
gh run view <RUN_ID> --log-failed
gh run rerun <RUN_ID> --failed
gh workflow run ci.yml --ref main
```

With curl:
```bash
  https://api.github.com/repos/$OWNER/$REPO/actions/workflows \
  | python3 -c "import sys,json; [print(f\"  {w['name']:30}  {w['state']}\") for w in json.load(sys.stdin)['workflows']]"
```

---

## 8. Codebase Inspection

Analyze repositories for LOC, language breakdown, and code-vs-comment ratios using `pygount`.

### Setup
```bash
pip install pygount
```

### Basic Summary
```bash
pygount --format=summary \
  --folders-to-skip=".git,node_modules,venv,.venv,__pycache__,.cache,dist,build,.next,.tox,.eggs" \
  .
```

**Always exclude dependency directories** to avoid hangs.

### Filter by Language
```bash
pygount --suffix=py --format=summary .           # Python only
pygount --suffix=py,yaml,yml --format=summary .  # Python + YAML
```

### Output Formats
```bash
pygount --format=summary .  # Summary table (recommended)
pygount --format=json .     # JSON for programmatic use
```

### Interpreting Results
Columns: Language, Files, Code, Comment, %. Special pseudo-languages: `__empty__`, `__binary__`, `__generated__`, `__duplicate__`, `__unknown__`.

### Pitfalls
- Markdown shows 0 code lines (classified as comments)
- JSON files may show low counts — use `wc -l` for accuracy
- For large monorepos, use `--suffix` to target specific languages

