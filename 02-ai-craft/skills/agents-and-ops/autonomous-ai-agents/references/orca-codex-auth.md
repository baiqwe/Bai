# Orca ADE — wiring a Codex / ChatGPT account

How Orca finds Codex credentials, what `auth.json` must contain, how to prove it works without
Verified against Orca v1.4.279 + `codex` 0.172.0 (ChatGPT Plus, device-auth login).

## Where Orca reads Codex auth

| Path | Role |
|---|---|
| `$HOME/.codex/auth.json` | **system default**. Read for identity display, legacy-auth migration, and used by any plain `codex` CLI run on the box |
| `$ORCA_USER_DATA_PATH/codex-runtime-home/home/auth.json` | **runtime home** — what agent launches actually use when no managed account is selected. On Linux default user-data path this is `~/.config/orca/…` |
| `$ORCA_USER_DATA_PATH/codex-accounts/<id>/home/auth.json` | **managed account** — one private home per `orca-ide account add` |

`orca-ide account list --json` → `codex.systemDefault` tells you which identity the host currently
resolves. With no managed account selected, dropping a file at the runtime home is enough for
launches; dropping one at `~/.codex` is enough for the UI to show a "System default" account.

## auth.json shape (codex 0.172)

```json
 "last_refresh": "2026-11-26T14:23:58Z"}
```

- **`id_token` must be a non-empty string.** `null` fails deserialization with
  `Error checking login status: failed to deserialize CLI auth from file: invalid credential JSON
  (Data at line 1 column N)`. Codex does **not** verify the signature locally — it only needs
  `access_token` to authenticate — so a placeholder string makes the CLI work.
- Orca derives identity from those fields: **email** ← `id_token` claims, **providerAccountId** ←
  `providerAccountId` stays correct — the account shows a blank name but works.
- `chatgpt_account_id` and `exp` are readable from the access token's JWT payload:
  `json.loads(base64.urlsafe_b64decode(tok.split('.')[1] + '=='))["https://api.openai.com/auth"]`.

## Prove it authenticates (cheap, non-destructive)

```bash
# 1. Orca's own view: identity + a live quota query. Filled rateLimits = the token really
#    authenticated against the ChatGPT backend, not just "file exists".
orca-ide account list --json | python3 -c "import sys,json;d=json.load(sys.stdin)['result'];print(json.dumps(d['codex'],indent=2));print(d['rateLimits']['codex'])"

# 2. Codex CLI itself, isolated from the host's real config:
mkdir -p ~/.codex-probe && cp auth.json ~/.codex-probe/     # not /tmp: codex warns "refusing to create PATH aliases under temporary dir"
cd ~ && CODEX_HOME=~/.codex-probe codex exec --skip-git-repo-check "Reply with exactly: OK"
```

Delete any probe dir afterwards — it holds a live refresh token.

## The copy-from-Hermes trap (tested)

Hermes' `openai-codex` credential pool (`profiles/<p>/auth.json` → `credential_pool`) stores
`access_token` + `refresh_token` + `base_url` only — **no `id_token`, no `account_id`**. You can
synthesize the missing fields (account_id from the JWT claim, placeholder id_token) and the copy
genuinely works: Orca shows `hasAuth: true, authKind: oauth`, correct `providerAccountId`, and live
quota. So "can we share it?" — yes, today.

It does not hold:

- **OAuth refresh tokens are single-use.** At access-token expiry, whichever consumer refreshes
  first rotates the token and the other's copy dies with `invalid_grant` / `refresh_token_reused`.
- **Hermes self-heals only one direction.** On a failed refresh it re-imports from
  `$CODEX_HOME/auth.json` (per-profile `HOME`, so `~/.codex` under the profile). Orca has no such
  recovery — it surfaces as "signed out" and needs a human.
- Observed lifetime for a ChatGPT Plus device login: **~9–10 days** on the access token, so the
  collision is latent and shows up later, not during the setup session. Saying "it works" is honest
  but incomplete; say when it breaks.

Use the copy only as a stopgap, and tell the user the expiry date you can decode from `exp`.

## Clean path: give Orca its own session

```bash
export PATH="$HOME/.npm-global/bin:$HOME/.local/bin:$PATH"   # see note below
orca-ide account add --agent codex
# → runs `codex login --device-auth`:
#   URL  https://auth.openai.com/codex/device
#   code 9 chars (e.g. 5NY5-P2E6G), 15-minute TTL
```

**Export PATH inside the command when running from a Hermes background/PTY shell.** Those shells
start with only `/usr/local/bin:/usr/bin:/bin:/usr/local/games:/usr/games`, so `account add` dies
instantly with `Could not launch 'codex'. Is it installed and on PATH? (spawn codex ENOENT)` even
though `command -v codex` works in an interactive call. `orcad` itself usually *does* have
`~/.npm-global/bin` in its env (check `/proc/<orcad-pid>/environ`), so this is a CLI-shell problem,
not a runtime problem — don't "fix" Orca's install over it.

ChatGPT accounts support concurrent sessions, so this leaves an existing Hermes/`xbai` token
untouched. The managed account gets a **real** `id_token` → email displays properly → no shared
refresh token → no future collision. Run it from the server shell and read the code off the
terminal: 9 characters, nothing to truncate, completable from any browser.

If you did the copy first, remove both files (`~/.codex/auth.json` and the runtime-home
`auth.json`) once the managed account exists, or the UI keeps a ghost "System default" account
with a blank email.

## Don't conflate the two codes

- `orca://pair?…` — ~450-char base64 environment pairing link. This is the one that gets
  redacted/truncated in tool output; see `remote-ade-clients.md` §Networking 5.
- `codex login --device-auth` — 9-character human code. If a user says a "pairing code" was
  truncated, check which one they mean before redesigning the auth flow.

