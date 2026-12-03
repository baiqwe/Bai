# Cron Job Configuration (2026-06-22)

## Current Job

```yaml
job_id: 0bd10a24347b
name: 每日外链提交 + DR报告
schedule: "0 6 * * *"          # Every day at 06:00 UTC
script: daily_backlink.sh      # Wrapper in ~/.hermes/scripts/
workdir: /opt/data/.backlink-bot
no_agent: true                 # Script runs directly, no LLM loop
deliver: origin                # Delivers to user's chat
state: scheduled
enabled: true
repeat: forever
```

## Why `no_agent=true`

**Problem observed (Jun 19-21):** Agent-driven cron (default mode) ran `node daily_backlink_bot.js` through an LLM session. The session hit tool-call limits (~50 calls) before the 4+ hour script finished. The cron showed `last_status: "error"` every day despite successful 49/49 submissions, because the LLM session errored, not the script.

**Fix (Jun 22):** Switched to `no_agent=true` — the scheduler runs the script directly as a subprocess. The script's stdout IS the delivered message. No LLM involved, so no tool-call budget, no context limits.

## ⚠️ The 120-second trap (root cause of months of silent failure)

Hermes cron runs a job's `script` with a **hard default timeout of 120 s**
(`cron/scheduler.py: _DEFAULT_SCRIPT_TIMEOUT = 120`). A wrapper that blocks on an
8–12 hour submission run is therefore **guaranteed** to report
`Script timed out after 120s: <path>` every single day.

Symptom that fooled us for months: `last_status: "error"` **while report files kept
appearing in `results/`**. Reason: killing the wrapper with SIGTERM orphans the `node`
child, which keeps running and finishes hours later — so the work completed and the
report existed, but nothing ever delivered it. **Before "fixing" a cron error, check
whether the artifacts are actually being produced.** An `error` status can mean
"delivery failed", not "work failed".

Two independent levers — use both:

1. **Raise the timeout** (per profile; the scheduler reads its own profile config):
   ```bash
   hermes config set cron.script_timeout_seconds 1200          # current profile
   hermes -p work config set cron.script_timeout_seconds 1200  # another profile
   # env override: HERMES_CRON_SCRIPT_TIMEOUT=1200
   ```
   Requires a **gateway restart** per profile to take effect.

2. **Never block the scheduler for hours anyway** — split into *start* + *deliver*.

### Pattern: detached start + marker-based delivery

Job A — start and return immediately (silent on success):

```bash
#!/bin/bash
set -u
cd /opt/data/.backlink-bot || { echo "❌ 工作目录不存在"; exit 1; }
mkdir -p logs results

# single-instance lock — skip if the previous run is still alive
if [ -f "$LOCK" ]; then
    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        echo "⚠️ 上一轮仍在运行（PID ${OLD_PID}），本轮跳过"; exit 0
    fi
    rm -f "$LOCK"
fi

setsid nohup node daily_backlink_bot.js > "$LOG_FILE" 2>&1 &
echo "$NEW_PID" > "$LOCK"

sleep 3
if ! kill -0 "$NEW_PID" 2>/dev/null; then
    echo "❌ 启动后立即退出，请检查日志：$LOG_FILE"; tail -20 "$LOG_FILE"; rm -f "$LOCK"; exit 1
fi
exit 0          # success → empty stdout → silent
```

`setsid` is what makes the child survive the wrapper's exit. (Inside a cron script
this is fine; the `nohup/setsid` ban applies to the *terminal tool*, not to scripts.)

Job B — deliver only when there is something genuinely new:

```bash
#!/bin/bash
set -u
cd /opt/data/.backlink-bot || exit 0

# still running → don't ship a half-written report
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then exit 0; fi

[ -z "$LATEST" ] && exit 0
# already delivered → silent
if [ -f "$MARKER" ] && [ ! "$LATEST" -nt "$MARKER" ]; then exit 0; fi

echo "✅ 每日外链提交完成（$(basename "$LATEST")）"
echo ""
cat "$LATEST"
touch "$MARKER"
exit 0
```

Schedule Job B **twice** (e.g. `0 19 * * *` and `30 5 * * *`) to cover overruns past
the expected finish time. The marker makes double-scheduling harmless — the second
tick stays silent.

**Verify detached launch without burning a real run**: copy the script to a temp dir,
`s#/opt/data/.backlink-bot#$T#g`, drop a fake `daily_backlink_bot.js` that sleeps 4 s
and writes a report, run it, then confirm the child survives and the report lands.
Strip `pkill` lines when testing — running `pkill`/`rm -rf` inline triggers the
destructive-command guard and the tool call gets blocked.

## Cron Management Commands

```bash
hermes cron list                       # List all jobs
hermes cron run 0bd10a24347b           # Trigger immediately
hermes cron pause 0bd10a24347b         # Pause (keep config)
hermes cron resume 0bd10a24347b        # Resume paused job
hermes cron remove 0bd10a24347b        # Delete job
```

Note: `hermes cron run` was deprecated in favor of `no_agent` mode. To trigger immediately, run the shell wrapper directly:
```bash
cd /opt/data/.backlink-bot && bash ~/.hermes/scripts/daily_backlink.sh
```

## Delivery Behavior

- `no_agent=true` + `deliver: origin` → stdout is sent verbatim to the user's chat
- Empty stdout → silently skipped (no message sent)
- Non-zero exit → error alert sent automatically

