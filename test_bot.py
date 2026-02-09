import logging
import sys
import telebot
from telebot import apihelper
from proxy_manager import setup_proxy

# تنظیم لاگ
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

TOKEN = '6611221371:AAFokXWzV8i6yJk255DecdbVBrxZNMUQeZA'


# شروع ربات
if __name__ == '__main__':
    # ─── مرحله ۱: بررسی اتصال و تنظیم پروکسی در صورت نیاز ───
    logger.info("🔧 بررسی اتصال...")
    connection_mode = setup_proxy()

    if connection_mode is None:
        logger.error("❌ اتصال به تلگرام برقرار نشد! خروج...")
        sys.exit(1)

    if connection_mode == "proxy":
        # فقط وقتی پروکسی لازمه ست کن
        logger.info("🔌 حالت پروکسی — SOCKS5 تنظیم شد")
        apihelper.proxy = {
            'https': 'socks5h://127.0.0.1:10810',
            'http': 'socks5h://127.0.0.1:10810'
        }
    else:
        logger.info("🌐 حالت مستقیم — VPN فعاله، بدون پروکسی")

    bot = telebot.TeleBot(TOKEN)

    # تابع مربوط به دستور /start
    @bot.message_handler(commands=['start'])
    def start(message):
        bot.reply_to(message, 'سلام! به ربات من خوش آمدید!')

    # تابع مربوط به دستور /help
    @bot.message_handler(commands=['help'])
    def help_command(message):
        bot.reply_to(message, 'در حال حاضر دستورات موجود: /start , /help')

    # ─── مرحله ۲: اجرای ربات ───
    logger.info("🤖 ربات در حال اجراست...")
    bot.infinity_polling(
        timeout=60,
        long_polling_timeout=30,
        logger_level=logging.INFO,
        allowed_updates=None
    )
