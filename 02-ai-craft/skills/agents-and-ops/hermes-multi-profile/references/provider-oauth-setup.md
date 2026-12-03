# Swapping a Profile's Brain to an OAuth Provider (openai-codex)

Turning an API-key profile (DeepSeek / OpenRouter) into one backed by a
**ChatGPT subscription** via OAuth, so a Telegram bot answers with Codex models
and the user pays subscription quota instead of per-token API. Verified
end-to-end on a headless server.

## Why bother

- Billed against ChatGPT Plus/Pro, not per-token.
- The bot keeps full Hermes tooling (files, terminal, web, memory, cron) — this
  is *not* the same as shelling out to `codex exec`, which has no memory,
  no multi-tool loop, and one prompt per process.

## Steps

### 1. Codex CLI (optional, but gives you `--version` for the API probe)

```bash
npm install -g @openai/codex
# npm global prefix here is ~/.npm-global — NOT on PATH
export PATH="$PATH:$HOME/.npm-global/bin"
codex --version          # codex-cli 0.172.0
```

### 2. Device-code OAuth login (headless-friendly)

```bash
hermes -p <profile> auth add openai-codex --no-browser
```

It prints and waits:

```
  1. Open this URL in your browser:
     https://auth.openai.com/codex/device

  2. Enter this code:
     XXXX-XXXX

Waiting for sign-in...
```

The user opens the URL on a phone, enters the code, approves. Then:

```
```

Confirm: `hermes -p <profile> auth status openai-codex` → `openai-codex: logged in`

Notes:
- The code expires in roughly 15 minutes — run this as a **background PTY
  process and poll** so you can hand the code to the user while it is live,
  instead of blocking the turn.
- No loopback listener and no callback-URL pasting required; the device flow is
  the whole point. `--manual-paste` exists for flows that *do* need a callback
  and is not needed here.
- Credential lands in `profiles/<p>/auth.json` under
  `credential_pool["openai-codex"][0]` with `access_token`, `refresh_token`,
  `base_url` = `https://chatgpt.com/backend-api/codex`.

### 3. ⚠️ The main trap: Hermes' bundled Codex model list is usually wrong

Hermes ships `DEFAULT_CODEX_MODELS = gpt-5.5 / gpt-5.4 / gpt-5.4-mini /
gpt-5.3-codex / gpt-5.3-codex-spark`, but the **ChatGPT-account catalog is
account-specific**. Picking a name off that list produced:

```
POST https://chatgpt.com/backend-api/codex/responses
{"model":"gpt-5.3-codex", ...}

HTTP 400
{"detail":"The 'gpt-5.3-codex' model is not supported when using Codex with a
  ChatGPT account.",
 "error":{"type":"invalid_request_error","code":"model_not_found",
          "subreason":"model_not_in_accessible_catalog"}}
```

That same account actually exposed `gpt-6.2-sol`, `gpt-6.2-astra`,
`gpt-6.1-terra`, `gpt-6.1-sol`, `gpt-6-astra`, `gpt-6-sol`, `gpt-6-luna`,
`gpt-5.6-sol/terra/luna`, `gpt-reserve` — none of them on Hermes' list.

**Always enumerate the real catalog first:** `scripts/list-codex-models.py`.

```bash
GET https://chatgpt.com/backend-api/codex/models?…
  OpenAI-Beta: responses=experimental
  originator: codex_cli_rs
```

The `client_version` query param is **required** — omitting it returns
`400 {'loc': ('query','client_version'), 'msg': 'Field required'}`.

### 4. Point the profile at it

```bash
hermes -p <profile> config set model.provider openai-codex
hermes -p <profile> config set model.default <slug-from-catalog>
```

Back up first: `cp profiles/<p>/config.yaml profiles/<p>/config.yaml.bak-$(date +%F)`
so a rollback is one `cp` away.

### 5. Verify — knowing that `-z` deliberately hides the reason

```bash
hermes -p <profile> -z "reply with the single word: OK"
```

On success you get the answer. On *any* provider failure it prints only:

```
hermes -z: no final response was produced; treating the run as failed.
```

No status code, no response body. **Do not conclude "Codex is broken" or start
reinstalling.** Go to step 6 and read the real error off the wire.

### 6. Direct backend probe

`scripts/probe-codex.sh <profile> <model>` — pulls `access_token` out of
`auth.json` and POSTs a minimal `responses` request, printing status + body.
That is what turns a silent failure into
`model_not_in_accessible_catalog` or `invalid_api_key`.

### 7. Fallback chain — the JSON-string trap

```bash
hermes -p <p> config set fallback_providers '[{"provider":"deepseek","model":"deepseek-v4-flash"}]'
```

writes a **string** into the config:

```yaml
fallback_providers: '[{"provider":"deepseek","model":"deepseek-v4-flash"}]'
```

which the chain loader cannot read (it expects a list of dicts). Rewrite that
line as real YAML — editing `profiles/<p>/config.yaml` with the file tools is
allowed, only the top-level Hermes `config.yaml` is guarded:

```yaml
fallback_providers:
- provider: deepseek
  model: deepseek-v4-flash
```

Verify: `hermes -p <p> fallback list`

```
Primary:   gpt-6.2-sol  (via openai-codex)

  Fallback chain (1 entry):
    1. deepseek-v4-flash  (via deepseek)
```

`hermes fallback add` is an interactive picker, so this YAML edit is the
scriptable route.

### 8. Restart the gateway

```bash
kill -TERM $(pgrep -f "hermes -p <profile> gateway")   # s6 respawns it
```

Confirm both:

```bash
tail profiles/<p>/logs/gateway.log | grep -E "Connected to Telegram|Active profile"
hermes -p <p> status          # Model: <slug>  /  Provider: OpenAI Codex
```

## Verification ladder (cheapest → most complete)

| Step | Command | Proves |
|:--|:--|:--|
| 1 | `auth status openai-codex` | credential stored |
| 2 | `list-codex-models.py` | model slug exists for this account |
| 3 | `probe-codex.sh` | backend accepts model + token |
| 4 | `hermes -p <p> -z "..."` | Hermes agent loop works |
| 5 | `hermes -p <p> status` | gateway profile config is what you think |
| 6 | message the bot in Telegram | end-to-end delivery |

Stop at the first failing rung — each earlier rung isolates one layer, so a
failure at rung 2 cannot be a gateway problem.

## Related

- Bundled `codex` skill covers driving the **CLI** (`codex exec`, sandbox flags,
  PTY requirement). This file is about the **provider inside Hermes**, which is a
  different mechanism with its own auth store.
- Codex CLI in a gateway/service context often needs
  `--sandbox danger-full-access` (bubblewrap uid-map failures) — see that skill.

