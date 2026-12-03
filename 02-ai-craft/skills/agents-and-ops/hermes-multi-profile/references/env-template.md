# .env Template for a Fresh Hermes Telegram Bot Profile

Copy this and replace the values:

```bash
```

## Verification

After writing to `/opt/data/profiles/<name>/.env`:

```bash
# 1. Check the file has all 4 lines (values will be redacted)
cat /opt/data/profiles/<name>/.env

# 2. Verify file size (~250 bytes for complete file with 4 env vars)
wc -c /opt/data/profiles/<name>/.env

# 3. Configure the model (fresh profiles have NO model)
hermes config set model.default deepseek-v4-flash --profile <name>
hermes config set model.provider deepseek --profile <name>

# 4. Wait for gateway restart, then check logs
tail -15 /opt/data/profiles/<name>/logs/gateway.log
# Look for: "Connecting to telegram..." → "Connected to Telegram"
# Look for: NO "No model configured" warning

# 5. Check gateway_state.json for platform connection
cat /opt/data/profiles/<name>/gateway_state.json | python3 -m json.tool
# Look for: "platforms":{"telegram":{"state":"connected"}}

# 6. Check profile list shows model
hermes profile list
# Expected: <name> — deepseek-v4-flash — running — <name>
```

## Copying API Keys (Critical)

**NEVER type API keys by hand.** The secret-redaction system masks keys in
terminal output, so you cannot visually verify what you wrote. Always copy
from the main `.env` using a quiet script:

```bash
python3 -c "
import re
with open('/opt/data/.env') as f:
    main = f.read()
kl = match.group(0) if match else ''
with open('/opt/data/profiles/<name>/.env') as f:
    p = f.read()
with open('/opt/data/profiles/<name>/.env', 'w') as f:
    f.write(p)
print('Copied, len:', len(kl.split('=',1)[1]))
"
```

## Common Env Var Mistakes

| Wrong / Missing | Correct Name | Symptom |
|:----------------|:-------------|:--------|
| `TELEGRAM_TOKEN` | `TELEGRAM_BOT_TOKEN` | Gateway runs but "No messaging platforms enabled" |
| (missing) | `TELEGRAM_ALLOWED_USERS` | Gateway runs but "All unauthorized users will be denied" |
| (missing) | `TELEGRAM_HOME_CHANNEL` | Bot works but reports may not deliver properly |
| (missing/guessed) | `DEEPSEEK_API_KEY` | "Provider authentication failed" — always copy, never type |
| (no model configured) | set via `hermes config set` | "No model configured — defaulting to deepseek-v4-pro" + auth failure |

