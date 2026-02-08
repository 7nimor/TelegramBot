TOKEN = '6611221371:AAFokXWzV8i6yJk255DecdbVBrxZNMUQeZA'

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# توکن ربات خود را اینجا قرار دهید


# تابع مربوط به دستور /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('سلام! به ربات من خوش آمدید!')


# تابع مربوط به دستور /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('در حال حاضر دستورات موجود: /start , /help')


# تابع اصلی
def main():
    # ساخت Application
    application = Application.builder().token(TOKEN).build()

    # اضافه کردن handler ها
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    # شروع ربات
    print("ربات در حال اجراست...")
    application.run_polling()


if __name__ == '__main__':
    main()