#!/bin/sh
# 启动拼豆图纸网页服务：./run_web.sh [端口]
PORT="${1:-8765}"
cd "$(dirname "$0")" || exit 1
exec python3 -m pindou.web --port "$PORT"
