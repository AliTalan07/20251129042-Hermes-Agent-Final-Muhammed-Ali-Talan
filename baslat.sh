#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "1) SQLite veritabani hazirlaniyor..."
python3 database.py

echo "2) Demo magaza sunucusu (port 8080) baslatiliyor..."
python3 -m http.server 8080 > /dev/null 2>&1 &
STORE_PID=$!

echo "3) Cift yonlu Telegram botu baslatiliyor (istege bagli)..."
python3 telegram_bot.py > telegram_bot.log 2>&1 &
BOT_PID=$!

echo "4) Web Dashboard (http://localhost:5000) baslatiliyor..."
echo "Kapatmak icin Ctrl+C tuslarina bas."
trap "kill $STORE_PID $BOT_PID 2>/dev/null || true" EXIT
python3 dashboard.py
