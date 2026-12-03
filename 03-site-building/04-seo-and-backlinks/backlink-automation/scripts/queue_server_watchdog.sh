#!/bin/bash
# 外链队列服务看门狗 —— 每 10 分钟检查一次，挂了就拉起来
# 健康时输出为空（静默），只有异常才输出 → 配合 no_agent cron 使用

LOG_DIR="/opt/data/.backlink-bot/logs"
PORT=8787
mkdir -p "$LOG_DIR"

if curl -s -m 5 "http://127.0.0.1:${PORT}/_health" > /dev/null 2>&1; then
    exit 0          # 健康，静默
fi

# 挂了 → 拉起
cd /opt/data/.backlink-bot/twoway || exit 1
setsid nohup python3 queue_server.py --port "$PORT" \
    >> "$LOG_DIR/queue-server.log" 2>&1 &
sleep 3

if curl -s -m 5 "http://127.0.0.1:${PORT}/_health" > /dev/null 2>&1; then
    echo "🔄 外链队列服务已重启 (端口 ${PORT})"
else
    echo "⚠️ 外链队列服务重启失败，检查 $LOG_DIR/queue-server.log"
fi
