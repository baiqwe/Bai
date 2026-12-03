# Telegram Gateway Troubleshooting Checklist

## Case A: Bot that WORKED before suddenly stops replying

Symptom: user reports "my bot stopped responding" on a profile that was fine earlier.

1. `hermes gateway status --profile <name>` — if it says **`✗ Gateway is not running`**, the process died. Common cause: a stray `SIGTERM` (e.g. from `s6-supervise` or a container restart). Confirm with `tail -50 /opt/data/profiles/<name>/logs/gateway.log` — look for `Received SIGTERM — initiating shutdown`.
2. Fix is simply to restart (the config was never wrong):
   ```bash
   kill $(cat /opt/data/profiles/<name>/gateway.pid) 2>/dev/null; sleep 2
   hermes gateway start --profile <name>
   ```
3. Confirm with `hermes gateway status --profile <name>` and look for `✓ telegram connected` in the log.
   - Note: `hermes` may not be on `PATH` in a fresh shell. If `hermes: command not found`, add the install venv's bin dir (this box: `export PATH="/opt/hermes/.venv/bin:$PATH"`).

## Case B: NEW bot that never replies

When a new Hermes Telegram bot doesn't respond:

## Step 1: Check Gateway is Running
```
hermes gateway status --profile <name>
```

## Step 2: Check Gateway Logs
```
tail -30 /opt/data/profiles/<name>/logs/gateway.log
```

## Step 3: Diagnose Common Errors

| Log Warning | Meaning | Fix |
|-------------|---------|-----|
| `No messaging platforms enabled` | Telegram platform not activating | Check `.env` has `TELEGRAM_BOT_TOKEN` (NOT `TELEGRAM_TOKEN`) |
| `No user allowlists configured` | Your user ID not authorized | Add `TELEGRAM_ALLOWED_USERS=<user_id>` to `.env` |
| `No model configured — defaulting to deepseek-v4-pro` | Profile has no model config | `hermes config set model.default deepseek-v4-flash --profile <name>` |
| `Provider authentication failed` | Wrong/missing API key | Sync `DEEPSEEK_API_KEY` from main `.env` to profile's `.env` |
| `Transient agent failure` | Generic provider error | Usually auth + model combo. Check all above. |

## Step 4: Verify .env File
```
cat /opt/data/profiles/<name>/.env
```
Must contain ALL of:
- `TELEGRAM_ALLOWED_USERS=<your_id>`
- `TELEGRAM_HOME_CHANNEL=<your_id>`

## Step 5: Restart Gateway
```bash
# From terminal (not from chat):
kill $(cat /opt/data/profiles/<name>/gateway.pid)
sleep 2
hermes gateway start --profile <name>
```

## Step 6: Test
Send a message to the bot. Check logs again for `inbound message` and `response ready`.

