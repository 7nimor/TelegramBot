#!/bin/bash
# اسکریپت مدیریت ربات تلگرام + v2ray
# استفاده: ./run.sh start | stop | restart | status

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
V2RAY_BIN="/usr/local/bin/v2ray"
V2RAY_CONFIG="$SCRIPT_DIR/v2ray_config.json"
V2RAY_PID_FILE="$SCRIPT_DIR/.v2ray.pid"
BOT_PID_FILE="$SCRIPT_DIR/.bot.pid"
VENV_DIR="$SCRIPT_DIR/tel_venv"
LOG_DIR="$SCRIPT_DIR/logs"

mkdir -p "$LOG_DIR"

start_v2ray() {
    if [ -f "$V2RAY_PID_FILE" ] && kill -0 "$(cat "$V2RAY_PID_FILE")" 2>/dev/null; then
        echo "⚡ v2ray از قبل در حال اجراست (PID: $(cat "$V2RAY_PID_FILE"))"
        return 0
    fi
    echo "🚀 شروع v2ray..."
    $V2RAY_BIN run -config "$V2RAY_CONFIG" >> "$LOG_DIR/v2ray.log" 2>&1 &
    echo $! > "$V2RAY_PID_FILE"
    sleep 2
    if kill -0 "$(cat "$V2RAY_PID_FILE")" 2>/dev/null; then
        echo "✅ v2ray شروع شد (PID: $(cat "$V2RAY_PID_FILE"))"
        return 0
    else
        echo "❌ v2ray نتونست شروع بشه! لاگ رو ببین: $LOG_DIR/v2ray.log"
        return 1
    fi
}

stop_v2ray() {
    if [ -f "$V2RAY_PID_FILE" ]; then
        local pid=$(cat "$V2RAY_PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null
            sleep 1
            echo "🛑 v2ray متوقف شد (PID: $pid)"
        fi
        rm -f "$V2RAY_PID_FILE"
    fi
}

start_bot() {
    if [ -f "$BOT_PID_FILE" ] && kill -0 "$(cat "$BOT_PID_FILE")" 2>/dev/null; then
        echo "⚡ ربات از قبل در حال اجراست (PID: $(cat "$BOT_PID_FILE"))"
        return 0
    fi
    echo "🤖 شروع ربات..."
    source "$VENV_DIR/bin/activate"
    cd "$SCRIPT_DIR"
    python test_bot.py >> "$LOG_DIR/bot.log" 2>&1 &
    echo $! > "$BOT_PID_FILE"
    sleep 3
    if kill -0 "$(cat "$BOT_PID_FILE")" 2>/dev/null; then
        echo "✅ ربات شروع شد (PID: $(cat "$BOT_PID_FILE"))"
        return 0
    else
        echo "❌ ربات نتونست شروع بشه! لاگ رو ببین: $LOG_DIR/bot.log"
        return 1
    fi
}

stop_bot() {
    if [ -f "$BOT_PID_FILE" ]; then
        local pid=$(cat "$BOT_PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null
            sleep 1
            echo "🛑 ربات متوقف شد (PID: $pid)"
        fi
        rm -f "$BOT_PID_FILE"
    fi
}

check_connection() {
    curl -x socks5h://127.0.0.1:10810 --connect-timeout 10 -s \
        "https://api.telegram.org/bot${TOKEN}/getMe" > /dev/null 2>&1
    return $?
}

# ───── Watchdog: مانیتور و ری‌استارت خودکار ─────
watchdog() {
    echo "👁️ Watchdog شروع شد — هر 30 ثانیه چک می‌کنه..."
    TOKEN="6611221371:AAFokXWzV8i6yJk255DecdbVBrxZNMUQeZA"
    local fail_count=0

    while true; do
        # چک v2ray
        if [ -f "$V2RAY_PID_FILE" ] && ! kill -0 "$(cat "$V2RAY_PID_FILE")" 2>/dev/null; then
            echo "$(date): ⚠️ v2ray مرده! ری‌استارت..." >> "$LOG_DIR/watchdog.log"
            start_v2ray
            sleep 3
        fi

        # چک ربات
        if [ -f "$BOT_PID_FILE" ] && ! kill -0 "$(cat "$BOT_PID_FILE")" 2>/dev/null; then
            echo "$(date): ⚠️ ربات مرده! ری‌استارت..." >> "$LOG_DIR/watchdog.log"
            start_bot
            sleep 3
        fi

        # تست اتصال هر 30 ثانیه
        if ! check_connection; then
            fail_count=$((fail_count + 1))
            echo "$(date): ⚠️ اتصال ناموفق ($fail_count)" >> "$LOG_DIR/watchdog.log"

            if [ $fail_count -ge 3 ]; then
                echo "$(date): 🔄 3 بار ناموفق! ری‌استارت v2ray..." >> "$LOG_DIR/watchdog.log"
                stop_v2ray
                sleep 2
                start_v2ray
                sleep 5
                fail_count=0
            fi
        else
            fail_count=0
        fi

        sleep 30
    done
}

show_status() {
    echo "═══════════════════════════════════"
    echo "  وضعیت ربات تلگرام"
    echo "═══════════════════════════════════"

    if [ -f "$V2RAY_PID_FILE" ] && kill -0 "$(cat "$V2RAY_PID_FILE")" 2>/dev/null; then
        echo "  v2ray:   ✅ فعال (PID: $(cat "$V2RAY_PID_FILE"))"
    else
        echo "  v2ray:   ❌ غیرفعال"
    fi

    if [ -f "$BOT_PID_FILE" ] && kill -0 "$(cat "$BOT_PID_FILE")" 2>/dev/null; then
        echo "  ربات:    ✅ فعال (PID: $(cat "$BOT_PID_FILE"))"
    else
        echo "  ربات:    ❌ غیرفعال"
    fi

    echo ""
    if check_connection; then
        echo "  اتصال:   ✅ تلگرام در دسترس"
    else
        echo "  اتصال:   ❌ تلگرام در دسترس نیست"
    fi
    echo "═══════════════════════════════════"
}

show_logs() {
    echo "═══ آخرین لاگ‌ها ═══"
    echo "--- v2ray ---"
    tail -5 "$LOG_DIR/v2ray.log" 2>/dev/null || echo "(خالی)"
    echo ""
    echo "--- ربات ---"
    tail -5 "$LOG_DIR/bot.log" 2>/dev/null || echo "(خالی)"
    echo ""
    echo "--- watchdog ---"
    tail -10 "$LOG_DIR/watchdog.log" 2>/dev/null || echo "(خالی)"
}

case "$1" in
    start)
        start_v2ray && start_bot
        echo ""
        echo "برای مانیتور خودکار: ./run.sh watchdog &"
        ;;
    stop)
        stop_bot
        stop_v2ray
        ;;
    restart)
        stop_bot
        stop_v2ray
        sleep 2
        start_v2ray && start_bot
        ;;
    status)
        show_status
        ;;
    watchdog)
        watchdog
        ;;
    logs)
        show_logs
        ;;
    *)
        echo "استفاده: $0 {start|stop|restart|status|watchdog|logs}"
        echo ""
        echo "  start     - شروع v2ray و ربات"
        echo "  stop      - توقف همه"
        echo "  restart   - ری‌استارت همه"
        echo "  status    - وضعیت فعلی"
        echo "  watchdog  - مانیتور و ری‌استارت خودکار"
        echo "  logs      - نمایش لاگ‌ها"
        exit 1
        ;;
esac

