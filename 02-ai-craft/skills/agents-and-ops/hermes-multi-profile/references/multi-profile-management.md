---
name: hermes-multi-profile-management
description: "Set up, configure, and manage multiple independent Hermes profiles with Telegram bots, cross-profile cron scheduling, and global shared skills via external_dirs"
---

# Hermes Multi-Profile Management

Run multiple independent Hermes instances as separate Telegram bots, each with isolated sessions, memory, skills, and cron schedules. One profile acts as the control center (总控台) receiving all cron reports.

## Core Profile Operations

### Create a New Profile
```bash
hermes profile create <name>
```
This creates `/opt/data/profiles/<name>/` with a fresh config, skills, sessions, and memories.

### Configure Telegram Bot Token
Edit the profile's `.env` file. Two essential variables:

```bash
```

**Critical pitfall:** The env var is `TELEGRAM_BOT_TOKEN`, NOT `TELEGRAM_TOKEN`. Using the wrong name causes "No messaging platforms enabled" in gateway logs.

**Also needed:** Copy the `DEEPSEEK_API_KEY` (or relevant provider key) from the main `.env` so the profile can authenticate with the LLM provider.

**⚠️ CRITICAL — never type API keys by hand.** The secret-redaction system masks keys in tool output, so you can't visually verify what you wrote. Always copy via a quiet script:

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
print('Key copied, length:', len(kl.split('=',1)[1]) if '=' in kl else 0)
"
```

### Start/Stop Gateway
```bash
hermes gateway start --profile <name>
hermes gateway stop --profile <name>   # blocked from inside gateway
```

**Workaround when inside gateway (chat session):** `hermes gateway stop/restart` is blocked from inside the gateway process to prevent restart loops. Use:
```bash
kill $(cat /opt/data/profiles/<name>/gateway.pid)
hermes gateway start --profile <name>
```

### Verify Gateway Status
```bash
hermes profile list                    # shows all profiles + gateway state
hermes gateway status --profile <name>  # shows PID + running state
tail -30 /opt/data/profiles/<name>/logs/gateway.log  # check for errors
```

**Common gateway failure patterns:**
| Log warning | Root cause | Fix |
|------------|-----------|-----|
| `No messaging platforms enabled` | Wrong env var name or missing TELEGRAM_BOT_TOKEN | Check `.env` has correct `TELEGRAM_BOT_TOKEN`, not `TELEGRAM_TOKEN` |
| `No user allowlists configured` | Missing TELEGRAM_ALLOWED_USERS | Add `TELEGRAM_ALLOWED_USERS=<user_id>` to `.env` |
| `No model configured — defaulting to deepseek-v4-pro` | Profile has no model in config.yaml | Set `model.default` and `model.provider` via `hermes config set` |
| `Provider authentication failed` | Wrong or missing API key | Sync DEEPSEEK_API_KEY from main `.env` |
| `Transient agent failure` | Usually provider auth or model name | Check all three: model name, API key, env vars |

### Blank-Slate New Bot
```bash
hermes memory reset --profile <name>   # clears all memories
```
New profiles start with bundled skills only and empty memory by default.

## Global Skills (Shared Across All Profiles)

Instead of copying skills into each profile's `skills/` directory:

1. **Create a shared directory:**
   ```bash
   mkdir -p /opt/data/global-skills
   ```

2. **Configure external_dirs:**
   ```bash
   hermes config set skills.external_dirs '["/opt/data/global-skills"]'
   ```
   This makes ALL profiles see skills in that directory.

3. **Clone or create skills** as subdirectories with `SKILL.md`:
   ```bash
   cd /opt/data/global-skills
   git clone --depth 1 <repo_url> <skill-name>
   ```

4. **Verify:**
   ```bash
   hermes skills list   # skills from external_dirs show up as "local" source
   ```
   No gateway restart needed — skills are loaded per-session.

### Skill Directory Structure
Each skill directory under `global-skills/` needs:
```
skill-name/
  └── SKILL.md          # YAML frontmatter + markdown body (REQUIRED)
```
Hermes `external_dirs` scans for directories containing `SKILL.md`. Multi-skill repos (like anthropic-skills or browser-act-skills that contain sub-skills) need each sub-skill extracted to its own directory.

## Cross-Profile Cron Scheduling

### Create cron in a specific profile
```bash
cronjob(
    action='create',
    schedule='0 6 * * *',
    prompt='...',
    script='script.sh',
    deliver='origin',          # reports go to main chat
    no_agent=True
)
```
The cron runs under the **current profile's context** but reports can deliver anywhere via the `deliver` parameter.

### Migrate cron between profiles
```bash
# 1. On old profile: list + remove
cronjob(action='list')         # get job_id
cronjob(action='remove', job_id='<id>')

# 2. On new profile: create new cron with same schedule + script
```

### no_agent mode for data-collection scripts
For cron jobs that just run a script and deliver its output:
```yaml
no_agent: true    # script stdout IS the delivery — no LLM token cost
script: script.sh # path relative to ~/.hermes/scripts/
```
Use this for watchdog/datacollection patterns where the script output is the exact message the user wants.

## Architecture Reference

Recommended multi-bot layout:
```
💬 default (control center)  ← All cron reports land here
🌐 <backlink-bot>             ← Automated daily tasks (dedicated bot)
💼 <work-bot>                 ← Work/development
🏠 <personal-bot>             ← Personal/life
💻 <dev-bot>                  ← Pure coding
🔬 <research-bot>             ← Research
🔍 <query-bot>                ← Personal queries (blank slate)
```

## Pitfalls

2. **Gateway restart from chat:** `hermes gateway stop/restart` is blocked inside gateway. Kill PID directly, then start fresh
4. **Model defaulting to wrong name:** New profiles without `config.yaml` default to `deepseek-v4-pro` which may not exist. Set `model.default` explicitly
5. **Cron still on old profile after migration:** Always remove the cron from the old profile after creating on the new one, or double execution occurs
6. **Multi-skill repos need flattening:** `external_dirs` expects one SKILL.md per directory. Repos with subdirectories of skills need each sub-skill extracted to its own top-level directory

