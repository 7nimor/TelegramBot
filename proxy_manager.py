"""
مدیریت خودکار پروکسی v2ray
- دریافت کانفیگ از سابسکریپشن
- پارس VLESS URI
- تست دسترسی سرورها
- ساخت کانفیگ v2ray با بهترین سرورها + لود بالانسر
- استارت v2ray و تأیید اتصال
"""

from __future__ import annotations

import json
import os
import platform
import signal
import socket
import subprocess
import sys
import time
import logging
from urllib.parse import parse_qs, unquote

IS_WINDOWS = platform.system() == "Windows"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ─── تنظیمات ───
# لیست سابسکریپشن‌ها — از همه دانلود می‌کنه و بهترین‌ها رو انتخاب می‌کنه
SUBSCRIPTION_URLS = [
    # سابسکریپشن اختصاصی
    "https://versub.vercel.app/guards/252ce5d36cd82e6c1a5083a5f96455b0",

    # ─── ریپوهای گیتهاب (رایگان، به‌روز خودکار) ───
    # yebekhe — TelegramV2rayCollector (فقط VLESS)
    "https://raw.githubusercontent.com/yebekhe/TelegramV2rayCollector/main/sub/base64/vless",

    # barry-far — V2ray-Configs
    "https://raw.githubusercontent.com/barry-far/V2ray-Configs/main/All_Configs_Sub.txt",

    # mahdibland — V2RayAggregator
    "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge_base64.txt",

    # soroushmirzaei — telegram-configs-collector (فقط VLESS)
    "https://raw.githubusercontent.com/soroushmirzaei/telegram-configs-collector/main/protocols/vless",

    # mfuu — v2ray
    "https://raw.githubusercontent.com/mfuu/v2ray/master/v2ray",

    # Pawdroid — Free-servers
    "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub",
    'https://raw.githubusercontent.com/Firmfox/Proxify/refs/heads/main/v2ray_configs/mixed/subscription-2.txt',
    'https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/filtered/subs/vmess.txt',
    'https://raw.githubusercontent.com/Surfboardv2ray/TGParse/main/splitted/vless',
]
V2RAY_BIN = "v2ray.exe" if IS_WINDOWS else "/usr/local/bin/v2ray"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "v2ray_config.json")
PID_FILE = os.path.join(BASE_DIR, ".v2ray.pid")
SOCKS_PORT = 10810
HTTP_PORT = 10809
MAX_SERVERS = 1
RETRY_INTERVAL = 10          # ثانیه بین هر دور تلاش
MAX_TOTAL_RETRIES = 0        # 0 = بی‌نهایت تلاش کن تا وصل بشه


def check_direct_connection(timeout: int = 10) -> bool:
    """
    بررسی اتصال مستقیم به تلگرام (بدون پروکسی).
    اگه VPN روی سیستم فعال باشه، مستقیم وصل می‌شه.
    """
    import requests

    logger.info("🔍 بررسی اتصال مستقیم به تلگرام (بدون پروکسی)...")

    try:
        resp = requests.get(
            "https://api.telegram.org",
            timeout=timeout
        )
        if resp.status_code:
            logger.info(f"  ✅ تلگرام مستقیم در دسترسه! (HTTP {resp.status_code})")
            logger.info("  ℹ️ به نظر VPN/اتصال آزاد فعاله — نیازی به پروکسی نیست.")
            return True
    except Exception as e:
        logger.info(f"  ❌ اتصال مستقیم ناموفق — {e}")

    return False


def _decode_base64(text: str) -> str:
    """دیکود base64 — اگه base64 نبود همون متن رو برمی‌گردونه"""
    import base64
    try:
        # اگه خطوط vless:// داره، base64 نیست
        if 'vless://' in text or 'vmess://' in text:
            return text
        # padding اضافه کن
        padded = text.strip() + '=' * (-len(text.strip()) % 4)
        decoded = base64.b64decode(padded).decode('utf-8', errors='ignore')
        if 'vless://' in decoded or 'vmess://' in decoded:
            return decoded
    except Exception:
        pass
    return text


def _fetch_one_subscription(url: str) -> list[str]:
    """دریافت لینک‌های VLESS از یک سابسکریپشن"""
    import urllib.request

    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode('utf-8', errors='ignore').strip()
    except Exception as e:
        logger.warning(f"  ⚠️ خطا: {e}")
        return []

    if not content:
        return []

    # دیکود base64 در صورت نیاز
    content = _decode_base64(content)

    lines = [line.strip() for line in content.splitlines() if line.strip()]
    return [l for l in lines if l.startswith('vless://')]


def parse_vless_uri(uri: str) -> dict | None:
    """پارس یک VLESS URI به دیکشنری"""
    try:
        without_scheme = uri[len('vless://'):]
        main_part, *name_part = without_scheme.split('#', 1)
        name = unquote(name_part[0]) if name_part else "unknown"

        user_part, rest = main_part.split('@', 1)
        uuid = user_part

        host_port, *query_part = rest.split('?', 1)
        if host_port.startswith('['):
            addr_end = host_port.index(']')
            address = host_port[1:addr_end]
            port = int(host_port[addr_end + 2:])
        else:
            parts = host_port.rsplit(':', 1)
            address = parts[0]
            port = int(parts[1])

        params = {}
        if query_part:
            params = parse_qs(query_part[0], keep_blank_values=True)
            params = {k: v[0] if len(v) == 1 else v for k, v in params.items()}

        return {
            'name': name,
            'uuid': uuid,
            'address': address,
            'port': port,
            'security': params.get('security', 'none'),
            'type': params.get('type', 'tcp'),
            'headerType': params.get('headerType', ''),
            'host': params.get('host', ''),
            'path': params.get('path', '/'),
            'sni': params.get('sni', ''),
            'fp': params.get('fp', ''),
            'serviceName': params.get('serviceName', ''),
            'mode': params.get('mode', ''),
        }
    except Exception as e:
        logger.debug(f"پارس ناموفق: {uri[:60]}... -> {e}")
        return None


def build_outbound(config: dict, tag: str) -> dict:
    """ساخت outbound v2ray از کانفیگ پارس شده"""
    outbound = {
        "tag": tag,
        "protocol": "vless",
        "settings": {
            "vnext": [{
                "address": config['address'],
                "port": config['port'],
                "users": [{
                    "id": config['uuid'],
                    "encryption": "none"
                }]
            }]
        },
        "streamSettings": {}
    }

    stream = outbound["streamSettings"]
    net_type = config['type']
    security = config['security']

    # ─── Transport ───
    if net_type == 'tcp':
        stream["network"] = "tcp"
        if config.get('headerType') == 'http':
            host = config.get('host', '')
            stream["tcpSettings"] = {
                "header": {
                    "type": "http",
                    "request": {
                        "version": "1.1",
                        "method": "GET",
                        "path": [config.get('path', '/')],
                        "headers": {
                            "Host": [host] if host else [],
                            "User-Agent": ["Mozilla/5.0"],
                            "Accept-Encoding": ["gzip, deflate"],
                            "Connection": ["keep-alive"],
                            "Pragma": "no-cache"
                        }
                    }
                }
            }

    elif net_type == 'ws':
        stream["network"] = "ws"
        ws_settings = {"path": config.get('path', '/')}
        if config.get('host'):
            ws_settings["headers"] = {"Host": config['host']}
        stream["wsSettings"] = ws_settings

    elif net_type == 'grpc':
        stream["network"] = "grpc"
        stream["grpcSettings"] = {
            "serviceName": config.get('serviceName', 'vless'),
            "multiMode": config.get('mode', '') == 'multi'
        }

    elif net_type == 'xhttp':
        stream["network"] = "splithttp"
        stream["splithttpSettings"] = {
            "path": config.get('path', '/'),
            "host": config.get('host', '')
        }

    else:
        stream["network"] = net_type

    # ─── Security (TLS) ───
    if security == 'tls':
        stream["security"] = "tls"
        tls_settings = {"allowInsecure": False}
        if config.get('sni'):
            tls_settings["serverName"] = config['sni']
        if config.get('fp'):
            tls_settings["fingerprint"] = config['fp']
        stream["tlsSettings"] = tls_settings

    return outbound


def test_server_reachability(address: str, port: int, timeout: float = 3) -> float:
    """تست دسترسی TCP — برمی‌گردونه لیتنسی (ثانیه) یا -1"""
    try:
        start = time.time()
        sock = socket.create_connection((address, port), timeout=timeout)
        elapsed = time.time() - start
        sock.close()
        return elapsed
    except Exception:
        return -1


def find_best_servers(vless_links: list[str]) -> list[dict]:
    """تست دسترسی و انتخاب بهترین سرورها"""
    configs = []
    for link in vless_links:
        parsed = parse_vless_uri(link)
        if parsed:
            configs.append(parsed)

    if not configs:
        return []

    logger.info(f"🔍 تست دسترسی {len(configs)} سرور...")

    reachable = []
    for cfg in configs:
        latency = test_server_reachability(cfg['address'], cfg['port'])
        if latency >= 0:
            cfg['tcp_latency'] = latency
            reachable.append(cfg)
            logger.info(f"  ✅ {cfg['name'][:40]:40s} ({cfg['address']}:{cfg['port']}) — {latency*1000:.0f}ms")
        else:
            logger.info(f"  ❌ {cfg['name'][:40]:40s} ({cfg['address']}:{cfg['port']})")

    if not reachable:
        logger.error("❌ هیچ سروری در دسترس نیست!")
        return []

    # مرتب‌سازی بر اساس سرعت TCP
    reachable.sort(key=lambda x: x['tcp_latency'])

    logger.info(f"\n🏆 {len(reachable)} سرور در دسترس — بهترین: {reachable[0]['name']}")
    return reachable[:MAX_SERVERS]


def generate_v2ray_config(servers: list[dict]) -> dict:
    """ساخت فایل کانفیگ v2ray"""
    outbounds = []
    tags = []

    for i, srv in enumerate(servers):
        tag = f"proxy-{i}" if i > 0 else "proxy"
        tags.append(tag)
        outbounds.append(build_outbound(srv, tag))

    outbounds.append({"tag": "direct", "protocol": "freedom", "settings": {}})

    config = {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "tag": "socks-in",
                "port": SOCKS_PORT,
                "listen": "127.0.0.1",
                "protocol": "socks",
                "settings": {"auth": "noauth", "udp": True}
            },
            {
                "tag": "http-in",
                "port": HTTP_PORT,
                "listen": "127.0.0.1",
                "protocol": "http",
                "settings": {}
            }
        ],
        "outbounds": outbounds,
    }

    if len(tags) > 1:
        config["routing"] = {
            "domainStrategy": "AsIs",
            "rules": [{
                "type": "field",
                "balancerTag": "balancer",
                "network": "tcp,udp"
            }],
            "balancers": [{
                "tag": "balancer",
                "selector": tags,
                "strategy": {"type": "leastPing"}
            }]
        }
        config["observatory"] = {
            "subjectSelector": tags,
            "probeURL": "https://api.telegram.org",
            "probeInterval": "60s",
            "enableConcurrency": True
        }

    return config


def kill_existing_v2ray():
    """توقف همه v2ray‌های در حال اجرا"""
    # از PID فایل
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, 'r') as f:
                pid = int(f.read().strip())
            if IS_WINDOWS:
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    capture_output=True, timeout=5
                )
            else:
                os.kill(pid, signal.SIGTERM)
            logger.info(f"🛑 v2ray قبلی متوقف شد (PID: {pid})")
        except (ProcessLookupError, ValueError, OSError):
            pass
        try:
            os.remove(PID_FILE)
        except OSError:
            pass

    if IS_WINDOWS:
        # پاکسازی هر v2ray روی ویندوز
        subprocess.run(
            ["taskkill", "/F", "/IM", "v2ray.exe"],
            capture_output=True, timeout=5
        )
    else:
        # از systemd
        subprocess.run(
            ["systemctl", "--user", "stop", "v2ray-bot.service"],
            capture_output=True, timeout=5
        )
        # پاکسازی هر v2ray کاربر فعلی
        subprocess.run(
            ["pkill", "-u", str(os.getuid()), "-f", "v2ray run"],
            capture_output=True
        )
    time.sleep(2)


def start_v2ray() -> bool:
    """شروع v2ray"""
    if not os.path.exists(CONFIG_PATH):
        logger.error("❌ فایل کانفیگ وجود نداره!")
        return False

    logger.info("🚀 شروع v2ray...")
    process = subprocess.Popen(
        [V2RAY_BIN, "run", "-config", CONFIG_PATH],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE
    )

    # صبر برای شروع کامل
    time.sleep(3)

    if process.poll() is not None:
        stderr = process.stderr.read().decode() if process.stderr else ""
        logger.error(f"❌ v2ray نتونست شروع بشه!\n{stderr[:500]}")
        return False

    with open(PID_FILE, 'w') as f:
        f.write(str(process.pid))

    logger.info(f"✅ v2ray شروع شد (PID: {process.pid})")
    return True


def verify_connection(max_retries: int = 5, wait_between: int = 3) -> bool:
    """تأیید اتصال به تلگرام از طریق پروکسی"""
    import requests

    logger.info("🔗 تأیید اتصال به تلگرام...")

    proxies = {
        'http': f'socks5h://127.0.0.1:{SOCKS_PORT}',
        'https': f'socks5h://127.0.0.1:{SOCKS_PORT}',
    }

    for i in range(max_retries):
        try:
            resp = requests.get(
                "https://api.telegram.org",
                proxies=proxies,
                timeout=20
            )
            code = resp.status_code
            logger.info(f"  ✅ تلاش {i+1}: اتصال برقرار (HTTP {code})")
            return True
        except Exception as e:
            logger.info(f"  ⏳ تلاش {i+1}/{max_retries}: هنوز وصل نشده — {e}")

        if i < max_retries - 1:
            time.sleep(wait_between)

    return False


def _try_once() -> bool:
    """
    یک دور تلاش سریع:
    سابسکریپشن‌ها رو یکی‌یکی می‌خونه، سرورها رو تست می‌کنه،
    و به اولین سرور فعال فوری وصل می‌شه — بدون صبر برای بقیه.
    """
    import random

    any_links_found = False

    # ─── ترتیب سابسکریپشن‌ها رو شافل کن تا هر دور از یه جا شروع بشه ───
    urls = list(SUBSCRIPTION_URLS)
    random.shuffle(urls)

    for idx, url in enumerate(urls, 1):
        short_url = url.split('/')[-1][:40] if '/' in url else url[:40]
        logger.info(f"📥 [{idx}/{len(urls)}] دریافت از: {short_url}...")

        # ─── ۱. دریافت ───
        links = _fetch_one_subscription(url)
        if not links:
            continue

        any_links_found = True
        logger.info(f"  📄 {len(links)} کانفیگ VLESS پیدا شد")

        # ─── ۲. پارس و تست سریع TCP ───
        reachable = []
        for link in links:
            parsed = parse_vless_uri(link)
            if not parsed:
                continue

            latency = test_server_reachability(parsed['address'], parsed['port'])
            if latency >= 0:
                parsed['tcp_latency'] = latency
                reachable.append(parsed)
                logger.info(f"  ✅ {parsed['name'][:40]:40s} — {latency*1000:.0f}ms")

                # به اندازه کافی سرور داریم → سریع برو وصل شو
                if len(reachable) >= MAX_SERVERS:
                    break

        if not reachable:
            logger.info(f"  ❌ هیچ سرور فعالی توی این منبع نبود")
            continue

        # ─── ۳. فوری وصل شو ───
        reachable.sort(key=lambda x: x['tcp_latency'])
        batch = reachable[:MAX_SERVERS]
        server_names = ', '.join(s['name'][:20] for s in batch)
        logger.info(f"⚡ وصل شدن به: {server_names}")

        kill_existing_v2ray()

        config = generate_v2ray_config(batch)
        with open(CONFIG_PATH, 'w') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

        if not start_v2ray():
            continue

        if verify_connection():
            logger.info("═" * 50)
            logger.info("  ✅ اتصال به تلگرام برقرار شد!")
            logger.info(f"  سرور: {server_names}")
            logger.info(f"  منبع: {short_url}")
            logger.info("═" * 50)
            return True
        else:
            logger.warning("⚠️ کار نکرد، منبع بعدی...")
            kill_existing_v2ray()

    if not any_links_found:
        logger.warning("⚠️ هیچ سابسکریپشنی جواب نداد! تلاش با کانفیگ قبلی...")
        if os.path.exists(CONFIG_PATH):
            kill_existing_v2ray()
            return start_v2ray() and verify_connection()

    logger.error("❌ این دور هیچ سروری کار نکرد.")
    return False


def setup_proxy() -> str | None:
    """
    فرآیند اصلی:
    ۱. اول چک می‌کنه آیا VPN/اتصال مستقیم فعاله
    ۲. اگه نبود → با تلاش مکرر پروکسی رو راه‌اندازی می‌کنه

    خروجی:
        "direct" → تلگرام مستقیم در دسترسه (VPN فعاله)
        "proxy"  → پروکسی v2ray راه‌اندازی شد
        None     → هیچ‌کدوم کار نکرد
    """
    # ─── مرحله ۰: بررسی اتصال مستقیم (VPN) ───
    if check_direct_connection():
        return "direct"

    logger.info("🔒 اتصال مستقیم نداری — شروع تنظیم پروکسی...")

    attempt = 0

    while True:
        attempt += 1
        logger.info("═" * 50)
        logger.info(f"  🚀 دور {attempt} — دریافت کانفیگ جدید و تلاش اتصال")
        logger.info("═" * 50)

        # هر دور دوباره VPN رو چک کن (شاید کاربر وسط کار VPN رو روشن کرده)
        if attempt > 1 and check_direct_connection():
            return "direct"

        try:
            if _try_once():
                return "proxy"
        except Exception as e:
            logger.error(f"❌ خطای غیرمنتظره در دور {attempt}: {e}")

        # بررسی حد تلاش
        if MAX_TOTAL_RETRIES > 0 and attempt >= MAX_TOTAL_RETRIES:
            logger.error(f"❌ بعد از {attempt} دور تلاش، اتصال برقرار نشد!")
            return None

        logger.info(f"⏳ {RETRY_INTERVAL} ثانیه صبر تا دور بعدی...")
        time.sleep(RETRY_INTERVAL)


if __name__ == '__main__':
    success = setup_proxy()
    sys.exit(0 if success else 1)
