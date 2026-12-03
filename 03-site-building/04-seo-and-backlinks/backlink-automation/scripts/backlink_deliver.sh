#!/bin/bash
# 投递外链报告：有新报告就发，没有就静默
set -u
cd /opt/data/.backlink-bot || exit 0

MARKER=results/.last_delivered
LOCK=run.lock

# 任务还在跑 → 不投递（避免半成品）
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then
    exit 0
fi

LATEST=$(ls -t results/report-*.md 2>/dev/null | head -1)
[ -z "$LATEST" ] && exit 0

# 已投递过就静默
if [ -f "$MARKER" ] && [ ! "$LATEST" -nt "$MARKER" ]; then
    exit 0
fi

echo "✅ 每日外链提交完成（$(basename "$LATEST")）"
echo ""
cat "$LATEST"
touch "$MARKER"
exit 0
