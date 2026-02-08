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

# پروکسی SOCKS5 از طریق v2ray
apihelper.proxy = {
    'https': 'socks5h://127.0.0.1:10810',
    'http': 'socks5h://127.0.0.1:10810'
}

bot = telebot.TeleBot(TOKEN)


# تابع مربوط به دستور /start
@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(message, 'سلام! به ربات من خوش آمدید!')


# تابع مربوط به دستور /help
@bot.message_handler(commands=['help'])
def help_command(message):
    bot.reply_to(message, 'در حال حاضر دستورات موجود: /start , /help')


# شروع ربات
if __name__ == '__main__':
    # ─── مرحله ۱: تنظیم خودکار پروکسی ───
    logger.info("🔧 تنظیم پروکسی...")
    if not setup_proxy():
        logger.error("❌ پروکسی تنظیم نشد! خروج...")
        sys.exit(1)

    # ─── مرحله ۲: اجرای ربات ───
    logger.info("🤖 ربات در حال اجراست...")
    bot.infinity_polling(
        timeout=60,
        long_polling_timeout=30,
        logger_level=logging.INFO,
        allowed_updates=None
    )
