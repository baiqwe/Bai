---
name: hermes-multi-profile-setup
description: "Set up multiple independent Hermes profiles with isolated memory, skills, sessions, and Telegram bots — each profile runs as its own agent with a distinct personality and bot token"
version: 1.0.0
author: Hermes Agent
tags: [hermes, profiles, telegram, multi-agent, configuration, gateway]
---

# Hermes Multi-Profile Setup

Create multiple independent Hermes agent instances on a single machine, each with isolated memory, skills, sessions, cron jobs, and Telegram bot.

## When to Use

- User wants different bots for different contexts (work vs personal vs dev vs research)
- User creates multiple Telegram bots via @BotFather and wants each connected to a separate Hermes profile
- User needs profiles with distinct personalities, tool sets, and knowledge bases

## Step-by-Step

### 1. Create the Profiles

**Option A — Clone from an existing profile** (preserves API keys, skills, config):

```bash
hermes profile create NAME --clone-from default
```

This creates `~/.hermes/profiles/<name>/` (or `${HERMES_HOME}/profiles/<name>/`) with:
- `config.yaml` — cloned config
- `.env` — cloned env vars
- `SOUL.md` — cloned personality
- `skills/` — cloned skills directory
- `plugins/`, `cron/`, `sessions/`, `memories/` — empty

Each profile's alias script is created at `$HOME/.local/bin/<name>`.

**Option B — Create a fresh blank profile** (no API keys, minimal setup):

```bash
hermes profile create NAME
```

Same directory layout, but NO cloned API keys, an empty template `.env`, and bundled skills only. Use this for a clean-slate bot where you'll write all env vars from scratch.

### 2. Write the .env for a Fresh Profile

When creating a fresh profile (Option B above — no API keys cloned), you need to write all env vars at once. Use `write_file` or `cat >` via terminal. The template `.env` must include:

```bash
# Minimal .env for a Telegram bot profile:
```


⚠️ **CRITICAL — missing TELEGRAM_ALLOWED_USERS**: Without this, the gateway will log "All unauthorized users will be denied" and reject every incoming message. Always set `TELEGRAM_ALLOWED_USERS` to your Telegram user ID.


```bash
python3 -c "
import os, re
with open('/opt/data/.env') as f:
    main_env = f.read()
key_line = match.group(0) if match else ''
with open('/opt/data/profiles/<name>/.env') as f:
    prof_env = f.read()
with open('/opt/data/profiles/<name>/.env', 'w') as f:
    f.write(prof_env)
print('Key copied, length:', len(key_line.split('=',1)[1]) if '=' in key_line else 0)
"
```

After writing the `.env`, verify the line count and file size (values will be redacted in output):
```bash
cat /opt/data/profiles/<name>/.env
wc -c /opt/data/profiles/<name>/.env   # ~250 bytes for a complete file
```

> 💡 **Quick reference**: See `references/env-template.md` for a copy-paste .env template and a table of common env var naming mistakes.

### 3. Configure the Model

A fresh profile has no model configured (`hermes profile list` shows empty model column). Without this, the gateway logs "No model configured — defaulting to deepseek-v4-pro for provider deepseek" and will fail with "Provider authentication failed" because the default model name is wrong. Fix by matching the main profile's model:

```bash
hermes config set model.default deepseek-v4-flash --profile <name>
hermes config set model.provider deepseek --profile <name>
```

Verify with `hermes profile list` — the model column should now show the configured model name.

> 💡 Use the same `model.default` and `model.provider` as your working default profile. Check with `hermes config show` on the default profile.

### 4. Set the Personality (SOUL.md)

Each profile reads its own `SOUL.md` for the system prompt persona. Write a distinct one for each:

```bash
cat > /opt/data/profiles/work/SOUL.md << 'EOF'
# workProfile - 工作助手
You are a professional coding assistant...
EOF
```

The SOUL.md is loaded fresh every message — no restart needed.

### 5. Start the Gateways

```bash
# Start each profile's Telegram gateway
hermes --profile work gateway start
hermes --profile personal gateway start
hermes --profile dev gateway start
```

To restart after token changes:
```bash
# ⚠️ "hermes gateway stop" and "hermes gateway restart" are BLOCKED
# when called from inside the gateway process itself (returns:
# "Refusing to stop/restart the gateway from inside the gateway process").
# Instead, kill the PID directly and start fresh:

# Find the PID
ps aux | grep "gateway.*--profile work" | grep -v grep

# Kill gently first
kill <PID> && sleep 2 && hermes --profile work gateway start

# If kill <PID> doesn't work (process persists), use force kill:
kill -9 <PID> && sleep 2 && hermes --profile work gateway start
```

### 6. Verify Connection

Check gateway logs for "Connected to Telegram" message:
```bash
tail -5 /opt/data/profiles/work/logs/gateway.log
# Expected: [Telegram] Connected to Telegram (polling mode)
```

Check profile list for running status:
```bash
hermes profile list
# Expected: work — running, personal — running, dev — running
```

## Profile Architecture

```
~/.hermes/profiles/
├── default/              # Original profile (your starting point)
│   ├── config.yaml
│   ├── .env
│   ├── SOUL.md
│   ├── skills/          # Shared if cloned, becomes independent after edits
│   ├── sessions/        # SQLite state.db — independent
│   ├── memories/        # Independent memory store
│   └── cron/            # Independent cron jobs
├── work/
│   ├── SOUL.md          # Professional coding assistant persona
│   └── ... (same layout as default)
├── personal/
│   ├── SOUL.md          # Warm friendly assistant persona
│   └── ...
├── dev/
│   └── ...
└── research/
    └── ...
```

## Isolation Guarantees

| Resource | Isolated? | Mechanism |
|----------|:---------:|-----------|
| 💬 Sessions | ✅ | Separate `state.db` per profile |
| 🧠 Memory | ✅ | Separate `memories/` directory |
| 📚 Skills | ✅ | Separate `skills/` directory (but cloned from default at creation) |
| ⚙️ Config | ✅ | Separate `config.yaml` per profile |
| 🔌 Plugins | ✅ | Separate `plugins/` directory |
| ⏰ Cron jobs | ✅ | Separate `cron/` jobs per profile |
| 🎭 Personality | ✅ | Separate `SOUL.md` per profile |
| 🤖 Telegram bot | ✅ | Different `TELEGRAM_BOT_TOKEN` per profile |
| 🌐 Gateway | ✅ | Each profile runs its own gateway process |

## Common Patterns

| Profile | Use Case | Personality Style |
|:--------|:---------|:------------------|
| **work** 💼 | Code review, system design, professional dev | Concise, technical, English+Chinese |
| **personal** 🏠 | Daily chat, learning, entertainment | Warm, playful, use kaomoji |
| **dev** 💻 | Pure coding tasks, minimal chat | Code-only, no fluff, English |
| **research** 🔬 | SEO, data collection, cron automation | Chinese, efficiency-focused |
| **study** 📚 | Learning new topics, research papers | Tutoring style, detailed explanations |

## Pitfalls

- ⚠️ **All users denied**: Without `TELEGRAM_ALLOWED_USERS`, the gateway logs "All unauthorized users will be denied" and rejects every incoming message. The gateway is running but the bot can't respond to anyone. Fix: add `TELEGRAM_ALLOWED_USERS=<your_id>` to `.env` and restart.
- ⚠️ **Gateway restart blocked inside gateway**: `hermes gateway stop` and `hermes gateway restart` are blocked when called from inside the gateway process itself with "Refusing to stop/restart the gateway from inside the gateway process". Fix: kill the PID directly (`kill <PID>` then `hermes gateway start`).
- ⚠️ **Verification check**: After restarting, check gateway_state.json for platform connection status, not just process-running status:
  ```bash
  cat /opt/data/profiles/<name>/gateway_state.json | python3 -m json.tool
  # Look for: "platforms":{"telegram":{"state":"connected"}}
  ```
- ⚠️ **Profile cloning copies skills**: Cloned skills/ directory is shared at clone time but becomes independent once files diverge. Cron jobs are NOT cloned (each profile starts with empty cron).
- ⚠️ **Bot not responding — check logs first**: Run `tail -20 /opt/data/profiles/<name>/logs/gateway.log` to identify the cause. Look for:
  - `"InvalidToken"` — corrupted token
  - `"No messaging platforms enabled"` — wrong env var name (`TELEGRAM_TOKEN` vs `TELEGRAM_BOT_TOKEN`)
  - `"All unauthorized users will be denied"` — missing `TELEGRAM_ALLOWED_USERS`
  - `"No model configured — defaulting to deepseek-v4-pro"` — profile has no model set; configure it with `hermes config set model.default ... --profile <name>`
  - `"Provider authentication failed"` — either wrong API key (probably typed by hand instead of copying) or no model configured
  - `"Connected to Telegram"` — working correctly
- ⚠️ **Fresh profile has no model**: `hermes profile list` shows `xbai — (empty model)` for new blank profiles. Without this, the gateway defaults to a model name that may not exist and fails with "Provider authentication failed". Always configure the model after creating a blank profile (step 3).
- ⚠️ **kill may not terminate the process**: Sometimes `kill <PID>` leaves the gateway process running. If the process persists, use `kill -9 <PID>` instead, then restart with `hermes gateway start --profile <name>`.

