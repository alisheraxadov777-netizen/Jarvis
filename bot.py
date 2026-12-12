"""Jarvis — targetolog uchun Telegram yordamchi."""
import logging
import os
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

from report import build_report, find_alerts
from sources import demo as source  # keyin: from sources import meta as source

load_dotenv()
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OWNER = int(os.environ["OWNER_CHAT_ID"]) if os.getenv("OWNER_CHAT_ID") else None
TZ = ZoneInfo(os.getenv("TIMEZONE", "Asia/Tashkent"))
REPORT_TIME = time.fromisoformat(os.getenv("REPORT_TIME", "09:00")).replace(tzinfo=TZ)
CPL_ALERT = float(os.getenv("CPL_ALERT", "5"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def is_owner(update: Update) -> bool:
    return OWNER is not None and update.effective_chat.id == OWNER


def make_report(day: date) -> str:
    campaigns = source.get_daily_stats(day)
    text = build_report(day, campaigns)
    alerts = find_alerts(campaigns, CPL_ALERT)
    if alerts:
        text += "\n\n<b>Diqqat:</b>\n" + "\n".join(alerts)
    return text


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salom! Men Jarvis 🤖\n"
        f"Sizning chat ID: {update.effective_chat.id}\n"
        "Uni .env faylidagi OWNER_CHAT_ID ga yozing.\n\n"
        "Buyruqlar:\n/bugun — bugungi holat\n/kecha — kechagi hisobot"
    )


async def today_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await update.message.reply_text(make_report(datetime.now(TZ).date()), parse_mode=ParseMode.HTML)


async def yesterday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    day = datetime.now(TZ).date() - timedelta(days=1)
    await update.message.reply_text(make_report(day), parse_mode=ParseMode.HTML)


async def daily_job(context: ContextTypes.DEFAULT_TYPE):
    day = datetime.now(TZ).date() - timedelta(days=1)
    await context.bot.send_message(OWNER, make_report(day), parse_mode=ParseMode.HTML)


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bugun", today_cmd))
    app.add_handler(CommandHandler("kecha", yesterday_cmd))
    if OWNER:
        app.job_queue.run_daily(daily_job, time=REPORT_TIME, name="daily_report")
        logging.info("Kunlik hisobot har kuni %s da yuboriladi", REPORT_TIME)
    app.run_polling()


if __name__ == "__main__":
    main()
