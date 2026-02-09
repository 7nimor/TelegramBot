"""
🎬 ربات دانلود فیلم و سریال تلگرام

📋 راه‌اندازی:
  1. توکن ربات رو از @BotFather بگیر و BOT_TOKEN رو پر کن
  2. کلید رایگان TMDB رو از لینک زیر بگیر و TMDB_API_KEY رو پر کن:
     https://www.themoviedb.org/settings/api
  3. اجرا:  python film_bot.py

🔄 فلو:
  کاربر اسم فیلم میفرسته → نتایج → انتخاب → جزئیات + پوستر
  → انتخاب کیفیت → انتخاب زیرنویس/دوبله → لینک دانلود
"""

import sys
import logging
import requests
import telebot
from telebot import types, apihelper
from proxy_manager import setup_proxy

# ═══════════════════════════════════════════
#               ⚙️ تنظیمات
# ═══════════════════════════════════════════

BOT_TOKEN = "6611221371:AAFokXWzV8i6yJk255DecdbVBrxZNMUQeZA"           # 👈 از @BotFather بگیر
TMDB_API_KEY = "eyJhbGciOiJIUzI1NiJ9.eyJhdWQiOiI2ZTI2ZjhkZGZmMmY1N2QyYWE3NWJmOWU0NTFlMzg3MCIsIm5iZiI6MTc3MDY0NzU4OC44NTYsInN1YiI6IjY5ODlmMDI0ZmNlYzY4MGFjZTVjYjQyYiIsInNjb3BlcyI6WyJhcGlfcmVhZCJdLCJ2ZXJzaW9uIjoxfQ.bFnIVBmpb6lhAG7XwxI14ZR7rvlWNETyxQK9aeELpbs"     # 👈 رایگان از themoviedb.org

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMG = "https://image.tmdb.org/t/p"

QUALITIES = ["480p", "720p", "1080p", "2160p"]
AUDIO_OPTIONS = {
    "dub": "🎙 دوبله فارسی",
    "sub": "📝 زیرنویس فارسی",
    "org": "🔊 زبان اصلی",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ذخیره وضعیت هر کاربر (نتایج جستجو، فیلم انتخابی، …)
user_data: dict = {}

# session برای درخواست‌های TMDB (بدون پروکسی — TMDB در ایران باز است)
api = requests.Session()


# ═══════════════════════════════════════════
#            🔎 توابع TMDB API
# ═══════════════════════════════════════════

def tmdb_search(query: str) -> list[dict]:
    """جستجوی فیلم و سریال"""
    try:
        resp = api.get(f"{TMDB_BASE}/search/multi", params={
            "api_key": TMDB_API_KEY,
            "query": query,
            "language": "fa",
            "include_adult": False,
        }, timeout=10)
        results = resp.json().get("results", [])
        # فقط فیلم و سریال (نه شخص)
        return [r for r in results if r.get("media_type") in ("movie", "tv")][:8]
    except Exception as e:
        logger.error(f"TMDB search error: {e}")
        return []


def tmdb_details(media_type: str, media_id: int) -> dict | None:
    """جزئیات کامل فیلم/سریال"""
    try:
        resp = api.get(f"{TMDB_BASE}/{media_type}/{media_id}", params={
            "api_key": TMDB_API_KEY,
            "language": "fa",
        }, timeout=10)
        return resp.json()
    except Exception as e:
        logger.error(f"TMDB details error: {e}")
        return None


def tmdb_details_en(media_type: str, media_id: int) -> dict | None:
    """جزئیات به انگلیسی (برای ساخت لینک دانلود)"""
    try:
        resp = api.get(f"{TMDB_BASE}/{media_type}/{media_id}", params={
            "api_key": TMDB_API_KEY,
            "language": "en",
        }, timeout=10)
        return resp.json()
    except Exception as e:
        return None


def poster_url(path: str, size: str = "w500") -> str | None:
    return f"{TMDB_IMG}/{size}{path}" if path else None


# ═══════════════════════════════════════════
#          📥 تولید لینک دانلود
# ═══════════════════════════════════════════
#
# 🔧 این تابع رو با منبع دانلود خودت جایگزین کن!
#    مثلاً: API سایت دانلود، لینک CDN خودت، یا …
#
# الان به‌صورت پیش‌فرض لینک جستجو در سایت‌های معروف
# می‌سازه تا ربات از همین الان کار کنه.

def get_download_links(
    title_en: str,
    year: str,
    media_type: str,
    quality: str,
    audio: str,
) -> list[dict]:
    """
    تولید لینک‌های دانلود.

    برای اتصال به منبع واقعی خودت، این تابع رو عوض کن.
    مثال:
        links = my_api.search(title_en, year, quality)
        return [{"name": "دانلود", "url": link} for link in links]
    """
    q = requests.utils.quote(f"{title_en} {year}")
    audio_label = AUDIO_OPTIONS.get(audio, audio)

    links = []

    if audio == "dub":
        links.append({
            "name": f"🔍 جستجو دوبله {quality}",
            "url": f"https://www.google.com/search?q={q}+دوبله+فارسی+{quality}+دانلود",
        })
    elif audio == "sub":
        links.append({
            "name": f"🔍 جستجو زیرنویس {quality}",
            "url": f"https://www.google.com/search?q={q}+{quality}+download+farsi+subtitle",
        })
    else:
        links.append({
            "name": f"🔍 جستجو {quality}",
            "url": f"https://www.google.com/search?q={q}+{quality}+download",
        })

    # لینک جستجوی زیرنویس
    links.append({
        "name": "📝 دانلود زیرنویس فارسی",
        "url": f"https://subscene.com/subtitles/searchbytitle?query={q}",
    })

    return links


# ═══════════════════════════════════════════
#          🎨 فرمت‌بندی پیام‌ها
# ═══════════════════════════════════════════

def format_movie_card(d: dict, media_type: str) -> str:
    """کارت اطلاعات فیلم/سریال"""
    title = d.get("title") or d.get("name") or "نامشخص"
    original = d.get("original_title") or d.get("original_name") or ""
    year = (d.get("release_date") or d.get("first_air_date") or "")[:4]
    rating = d.get("vote_average", 0)
    overview = d.get("overview") or "خلاصه‌ای موجود نیست."
    genres = "، ".join(g["name"] for g in d.get("genres", []))

    icon = "🎬" if media_type == "movie" else "📺"
    stars = "⭐" * max(1, min(round(rating / 2), 5))

    lines = [
        f"{icon} *{title}*",
        f"🔤 _{original}_" if original and original != title else "",
        f"📅 سال: *{year}*" if year else "",
        f"{stars} امتیاز: *{rating:.1f}*/10",
        f"🎭 ژانر: {genres}" if genres else "",
    ]

    if media_type == "tv":
        seasons = d.get("number_of_seasons", "?")
        episodes = d.get("number_of_episodes", "?")
        lines.append(f"📋 {seasons} فصل — {episodes} قسمت")

    lines.append("")
    if len(overview) > 400:
        overview = overview[:400] + "…"
    lines.append(f"📝 {overview}")

    return "\n".join(l for l in lines if l)


def result_title(r: dict) -> str:
    """عنوان کوتاه برای دکمه نتایج"""
    title = r.get("title") or r.get("name") or "?"
    year = (r.get("release_date") or r.get("first_air_date") or "")[:4]
    icon = "🎬" if r.get("media_type") == "movie" else "📺"
    return f"{icon} {title}" + (f" ({year})" if year else "")


# ═══════════════════════════════════════════
#             🤖 هندلرهای ربات
# ═══════════════════════════════════════════

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")


@bot.message_handler(commands=["start"])
def cmd_start(msg):
    text = (
        "🎬 *ربات دانلود فیلم و سریال*\n\n"
        "📌 کافیه اسم فیلم یا سریال رو بفرستی!\n\n"
        "مثال:\n"
        "• `Inception`\n"
        "• `تلقین`\n"
        "• `Breaking Bad`\n\n"
        "بعد کیفیت و زیرنویس/دوبله رو انتخاب کن "
        "و لینک دانلود رو بگیر ✅"
    )
    bot.send_message(msg.chat.id, text)


@bot.message_handler(commands=["help"])
def cmd_help(msg):
    text = (
        "📖 *راهنما*\n\n"
        "1️⃣ اسم فیلم/سریال رو بنویس\n"
        "2️⃣ از لیست نتایج انتخاب کن\n"
        "3️⃣ کیفیت رو انتخاب کن\n"
        "4️⃣ زیرنویس یا دوبله رو انتخاب کن\n"
        "5️⃣ لینک دانلود رو بگیر 🎉\n\n"
        "🔄 /start — شروع مجدد"
    )
    bot.send_message(msg.chat.id, text)


# ─── جستجو: کاربر اسم فیلم می‌فرسته ───
@bot.message_handler(func=lambda m: m.text and not m.text.startswith("/"))
def handle_search(msg):
    query = msg.text.strip()
    if len(query) < 2:
        bot.reply_to(msg, "⚠️ لطفاً حداقل ۲ حرف بنویس.")
        return

    wait = bot.reply_to(msg, "🔍 در حال جستجو...")

    results = tmdb_search(query)
    if not results:
        bot.edit_message_text(
            "😕 نتیجه‌ای پیدا نشد. اسم دیگه‌ای امتحان کن.",
            msg.chat.id, wait.message_id,
        )
        return

    # ذخیره نتایج برای callback
    user_data[msg.chat.id] = {"results": results, "query": query}

    # ساخت دکمه‌ها
    kb = types.InlineKeyboardMarkup(row_width=1)
    for r in results:
        kb.add(types.InlineKeyboardButton(
            text=result_title(r),
            callback_data=f"m:{r['media_type']}:{r['id']}",
        ))

    bot.edit_message_text(
        f"🔍 نتایج جستجو برای *{query}*:\n\nیکی رو انتخاب کن 👇",
        msg.chat.id, wait.message_id,
        reply_markup=kb, parse_mode="Markdown",
    )


# ─── انتخاب فیلم/سریال ───
@bot.callback_query_handler(func=lambda c: c.data.startswith("m:"))
def cb_select_media(call):
    _, media_type, media_id = call.data.split(":")
    media_id = int(media_id)

    bot.answer_callback_query(call.id, "⏳ دریافت اطلاعات...")

    details_fa = tmdb_details(media_type, media_id)
    details_en = tmdb_details_en(media_type, media_id)
    if not details_fa:
        bot.answer_callback_query(call.id, "❌ خطا در دریافت اطلاعات", show_alert=True)
        return

    # ذخیره اطلاعات
    ud = user_data.setdefault(call.message.chat.id, {})
    ud["selected"] = details_fa
    ud["selected_en"] = details_en
    ud["media_type"] = media_type

    # کارت اطلاعاتی
    card = format_movie_card(details_fa, media_type)

    # دکمه‌های کیفیت
    kb = types.InlineKeyboardMarkup(row_width=2)
    for q in QUALITIES:
        kb.add(types.InlineKeyboardButton(
            text=f"📊 {q}",
            callback_data=f"q:{media_id}:{q}",
        ))
    kb.add(types.InlineKeyboardButton("🔙 بازگشت", callback_data="b:s"))

    # ارسال پوستر + اطلاعات
    img = poster_url(details_fa.get("poster_path"))
    try:
        if img:
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.send_photo(
                call.message.chat.id, img,
                caption=card + "\n\n📊 *کیفیت مورد نظر رو انتخاب کن:*",
                reply_markup=kb, parse_mode="Markdown",
            )
        else:
            bot.edit_message_text(
                card + "\n\n📊 *کیفیت مورد نظر رو انتخاب کن:*",
                call.message.chat.id, call.message.message_id,
                reply_markup=kb, parse_mode="Markdown",
            )
    except Exception:
        bot.send_message(
            call.message.chat.id,
            card + "\n\n📊 *کیفیت مورد نظر رو انتخاب کن:*",
            reply_markup=kb, parse_mode="Markdown",
        )


# ─── انتخاب کیفیت ───
@bot.callback_query_handler(func=lambda c: c.data.startswith("q:"))
def cb_select_quality(call):
    _, media_id, quality = call.data.split(":")

    ud = user_data.get(call.message.chat.id, {})
    ud["quality"] = quality

    kb = types.InlineKeyboardMarkup(row_width=1)
    for key, label in AUDIO_OPTIONS.items():
        kb.add(types.InlineKeyboardButton(
            text=label,
            callback_data=f"a:{media_id}:{quality}:{key}",
        ))
    kb.add(types.InlineKeyboardButton(
        "🔙 بازگشت به کیفیت‌ها",
        callback_data=f"m:{ud.get('media_type', 'movie')}:{media_id}",
    ))

    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_caption(
            caption=f"📊 کیفیت: *{quality}*\n\n🎧 *نوع صدا رو انتخاب کن:*",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=kb,
            parse_mode="Markdown",
        )
    except Exception:
        try:
            bot.edit_message_text(
                f"📊 کیفیت: *{quality}*\n\n🎧 *نوع صدا رو انتخاب کن:*",
                call.message.chat.id, call.message.message_id,
                reply_markup=kb, parse_mode="Markdown",
            )
        except Exception:
            bot.send_message(
                call.message.chat.id,
                f"📊 کیفیت: *{quality}*\n\n🎧 *نوع صدا رو انتخاب کن:*",
                reply_markup=kb, parse_mode="Markdown",
            )


# ─── انتخاب نوع صدا → لینک دانلود ───
@bot.callback_query_handler(func=lambda c: c.data.startswith("a:"))
def cb_select_audio(call):
    _, media_id, quality, audio = call.data.split(":")

    ud = user_data.get(call.message.chat.id, {})
    details_en = ud.get("selected_en") or {}
    details_fa = ud.get("selected") or {}
    media_type = ud.get("media_type", "movie")

    title_en = details_en.get("title") or details_en.get("name") or "Unknown"
    title_fa = details_fa.get("title") or details_fa.get("name") or title_en
    year = (details_en.get("release_date") or details_en.get("first_air_date") or "")[:4]
    audio_label = AUDIO_OPTIONS.get(audio, audio)

    bot.answer_callback_query(call.id, "📥 ساخت لینک...")

    links = get_download_links(title_en, year, media_type, quality, audio)

    # ساخت پیام
    icon = "🎬" if media_type == "movie" else "📺"
    text = (
        f"{icon} *{title_fa}*\n"
        f"🔤 {title_en} ({year})\n"
        f"📊 کیفیت: *{quality}*\n"
        f"🎧 صدا: *{audio_label}*\n\n"
        f"📥 *لینک‌های دانلود:*"
    )

    kb = types.InlineKeyboardMarkup(row_width=1)
    for link in links:
        kb.add(types.InlineKeyboardButton(
            text=link["name"],
            url=link["url"],
        ))
    kb.add(types.InlineKeyboardButton(
        "🔙 بازگشت به کیفیت‌ها",
        callback_data=f"m:{media_type}:{media_id}",
    ))
    kb.add(types.InlineKeyboardButton(
        "🔍 جستجوی جدید",
        callback_data="b:new",
    ))

    try:
        bot.edit_message_caption(
            caption=text,
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=kb,
            parse_mode="Markdown",
        )
    except Exception:
        try:
            bot.edit_message_text(
                text, call.message.chat.id, call.message.message_id,
                reply_markup=kb, parse_mode="Markdown",
            )
        except Exception:
            bot.send_message(
                call.message.chat.id, text,
                reply_markup=kb, parse_mode="Markdown",
            )


# ─── دکمه‌های بازگشت ───
@bot.callback_query_handler(func=lambda c: c.data.startswith("b:"))
def cb_back(call):
    action = call.data[2:]
    bot.answer_callback_query(call.id)

    if action == "s":
        # بازگشت به نتایج جستجو
        ud = user_data.get(call.message.chat.id, {})
        results = ud.get("results", [])
        query = ud.get("query", "")
        if not results:
            bot.send_message(call.message.chat.id, "🔍 یه اسم فیلم بفرست!")
            return

        kb = types.InlineKeyboardMarkup(row_width=1)
        for r in results:
            kb.add(types.InlineKeyboardButton(
                text=result_title(r),
                callback_data=f"m:{r['media_type']}:{r['id']}",
            ))

        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            f"🔍 نتایج جستجو برای *{query}*:\n\nیکی رو انتخاب کن 👇",
            reply_markup=kb, parse_mode="Markdown",
        )

    elif action == "new":
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
        except Exception:
            pass
        bot.send_message(
            call.message.chat.id,
            "🔍 اسم فیلم یا سریال جدید رو بفرست!"
        )


# ═══════════════════════════════════════════
#             🚀 اجرای اصلی
# ═══════════════════════════════════════════

if __name__ == "__main__":
    # ─── بررسی تنظیمات ───
    if "YOUR_" in BOT_TOKEN:
        print("❌ لطفاً BOT_TOKEN رو تنظیم کن!")
        print("   توکن رو از @BotFather در تلگرام بگیر.")
        sys.exit(1)

    if "YOUR_" in TMDB_API_KEY:
        print("❌ لطفاً TMDB_API_KEY رو تنظیم کن!")
        print("   کلید رایگان رو از اینجا بگیر:")
        print("   https://www.themoviedb.org/settings/api")
        sys.exit(1)

    # ─── مرحله ۱: تنظیم اتصال ───
    logger.info("🔧 بررسی اتصال...")
    connection_mode = setup_proxy()

    if connection_mode is None:
        logger.error("❌ اتصال برقرار نشد!")
        sys.exit(1)

    if connection_mode == "proxy":
        logger.info("🔌 پروکسی SOCKS5 فعال شد")
        apihelper.proxy = {
            "https": "socks5h://127.0.0.1:10810",
            "http": "socks5h://127.0.0.1:10810",
        }
    else:
        logger.info("🌐 اتصال مستقیم — بدون پروکسی")

    # ─── مرحله ۲: اجرای ربات ───
    logger.info("🎬 ربات فیلم و سریال شروع شد!")
    bot.infinity_polling(
        timeout=60,
        long_polling_timeout=30,
        logger_level=logging.INFO,
    )

