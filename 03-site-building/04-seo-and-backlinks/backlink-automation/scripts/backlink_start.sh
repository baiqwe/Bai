#!/bin/bash
# 后台启动外链任务，立即返回（任务本身要跑 8-12 小时）
# 输出为空 = cron 静默，不打扰用户；有输出 = 异常提示
set -u
cd /opt/data/.backlink-bot || { echo "❌ 工作目录不存在"; exit 1; }

LOCK=/opt/data/.backlink-bot/run.lock
mkdir -p logs results

# 单实例锁：上一轮还在跑就跳过
if [ -f "$LOCK" ]; then
    OLD_PID=$(cat "$LOCK" 2>/dev/null)
    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        echo "⚠️ 上一轮外链任务仍在运行（PID ${OLD_PID}），本轮跳过"
        exit 0
    fi
    rm -f "$LOCK"
fi

# 清理残留 chrome
pkill -f 'chrome.*playwright.*headless' 2>/dev/null || true

LOG_FILE="logs/wrapper-$(date -u +%Y-%m-%dT%H-%M-%S).log"
setsid nohup node daily_backlink_bot.js > "$LOG_FILE" 2>&1 &
NEW_PID=$!
echo "$NEW_PID" > "$LOCK"

sleep 3
if ! kill -0 "$NEW_PID" 2>/dev/null; then
    echo "❌ 外链任务启动后立即退出，请检查日志：$LOG_FILE"
    tail -20 "$LOG_FILE" 2>/dev/null
    rm -f "$LOCK"
    exit 1
fi

# 成功启动 → 静默
exit 0
