#!/usr/bin/env bash
# 每日把提交明细同步到 Google Sheet「每日提交记录」
# 静默成功；出错才输出（no_agent 模式下空输出=不打扰用户）
set -uo pipefail
cd /opt/data/.backlink-bot || exit 1

LOG="logs/sheet_sync-$(date -u +%Y-%m-%d).log"
mkdir -p logs

OUT=$(python3 sync_to_sheet.py --daily 2>&1)
RC=$?
echo "[$(date -u +%FT%TZ)] rc=$RC" >> "$LOG"
echo "$OUT" >> "$LOG"

if [ $RC -ne 0 ] || echo "$OUT" | grep -q "❌\|Traceback"; then
  echo "❌ Google Sheet 每日同步失败"
  echo "$OUT" | tail -15
  exit 1
fi

# 成功时静默
exit 0
