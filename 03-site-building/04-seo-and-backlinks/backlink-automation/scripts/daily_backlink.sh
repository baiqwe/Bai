#!/bin/bash
cd /opt/data/.backlink-bot

# Generate log filename with timestamp
LOG_FILE="logs/wrapper-$(date -u +%Y-%m-%dT%H-%M-%S).log"

# ── Step 0: 重建平台能力台账（成功/失败统计 → 决定优先发哪些）──
if [ -f build_platform_ledger.py ]; then
    python3 build_platform_ledger.py > "logs/ledger-$(date -u +%Y-%m-%dT%H-%M-%S).log" 2>&1 \
        && echo "📊 平台台账已更新" >> "$LOG_FILE" \
        || echo "⚠️ 台账构建失败，将使用上一次的台账" >> "$LOG_FILE"
fi

# Run the node script - capture full output to log, grace time for cleanup
# Use EXIT 0 trick: save node's exit code but always deliver report if it exists
EXIT_CODE=0
node daily_backlink_bot.js > "$LOG_FILE" 2>&1 || EXIT_CODE=$?

# Deliver report if it was generated (node could complete OR timeout — either way)
LATEST_REPORT=$(ls -t results/report-*.md 2>/dev/null | head -1)
if [ -n "$LATEST_REPORT" ]; then
    # Sleep briefly to ensure report file is fully flushed to disk
    sleep 1
    echo "✅ 每日外链提交完成"
    echo ""
    cat "$LATEST_REPORT"
    exit 0
fi

# No report — something went wrong
echo "⚠️ 报告未生成，请检查日志"
echo "日志文件: $LOG_FILE"
echo "Node exit code: $EXIT_CODE"
exit 1
