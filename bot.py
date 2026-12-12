"""Jarvis — targetolog uchun Telegram yordamchi (Oqim CRM nazorati)."""
import logging
import os
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

from telegram import Update  # noqa: E402
from telegram.constants import ParseMode  # noqa: E402
from telegram.ext import Application, CommandHandler, ContextTypes  # noqa: E402

from html import escape  # noqa: E402

from report import build_report  # noqa: E402

if os.getenv("CRM_URL"):
    from sources import crm as source
else:
    from sources import demo as source

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OWNER = int(os.environ["OWNER_CHAT_ID"]) if os.getenv("OWNER_CHAT_ID") else None
TZ = ZoneInfo(os.getenv("TIMEZONE", "Asia/Tashkent"))
REPORT_TIME = time.fromisoformat(os.getenv("REPORT_TIME", "09:00")).replace(tzinfo=TZ)
CHECK_MINUTES = int(os.getenv("CHECK_MINUTES", "15"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("jarvis")


def is_owner(update: Update) -> bool:
    return OWNER is not None and update.effective_chat.id == OWNER


async def report_for(day, title):
    try:
        return build_report(await source.get_stats(day), title)
    except Exception as e:  # noqa: BLE001
        log.exception("Hisobot xatosi")
        return f"❗ CRM'dan ma'lumot olib bo'lmadi: {e}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salom! Men Jarvis 🤖\n"
        f"Sizning chat ID: {update.effective_chat.id}\n"
        "Uni .env faylidagi OWNER_CHAT_ID ga yozing.\n\n"
        "Buyruqlar:\n/bugun — bugungi holat\n/kecha — kechagi hisobot"
        + ("" if os.getenv("CRM_URL") else "\n\n(Hozir demo ma'lumot ko'rsatilmoqda)")
    )


async def today_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        text = await report_for(datetime.now(TZ).date(), "Bugungi holat")
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def yesterday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        text = await report_for(datetime.now(TZ).date() - timedelta(days=1), "Kunlik hisobot")
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def daily_job(context: ContextTypes.DEFAULT_TYPE):
    text = await report_for(datetime.now(TZ).date() - timedelta(days=1), "Kunlik hisobot")
    await context.bot.send_message(OWNER, text, parse_mode=ParseMode.HTML)


async def watch_job(context: ContextTypes.DEFAULT_TYPE):
    """Har bir necha daqiqada CRM'ni tekshiradi; faqat YANGI muammo paydo bo'lsa xabar beradi."""
    try:
        stats = await source.get_stats(datetime.now(TZ).date())
    except Exception as e:  # noqa: BLE001
        log.warning("Tekshiruv xatosi: %s", e)
        return
    prev = context.bot_data.get("watch")
    cur, msgs = {}, []
    for p in stats["projects"]:
        name, pid = escape(p["name"]), p["id"]
        u, o = p.get("untouched30m", 0), p.get("overdueReminders", 0)
        errs = {f"{e.get('name')}: {e.get('last_error')}" for e in p.get("metaErrors", [])}
        cur[pid] = {"u": u, "o": o, "e": errs}
        if prev is None:
            continue  # birinchi tekshiruvda faqat holatni eslab qoladi
        old = prev.get(pid, {"u": 0, "o": 0, "e": set()})
        if u > old["u"]:
            msgs.append(f"⏰ {name}: yana {u - old['u']} ta lid 30 daqiqadan beri javobsiz (jami {u})")
        if o > old["o"]:
            msgs.append(f"🔔 {name}: yana {o - old['o']} ta qayta aloqa vaqti o'tib ketdi (jami {o})")
        for e in sorted(errs - old["e"]):
            msgs.append(f"🚨 {name}: Facebook ulanishida xato — {escape(e)}")
    context.bot_data["watch"] = cur
    if msgs:
        await context.bot.send_message(OWNER, "<b>Jarvis ogohlantiradi:</b>\n" + "\n".join(msgs), parse_mode=ParseMode.HTML)


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bugun", today_cmd))
    app.add_handler(CommandHandler("kecha", yesterday_cmd))
    if OWNER:
        app.job_queue.run_daily(daily_job, time=REPORT_TIME, name="daily_report")
        app.job_queue.run_repeating(watch_job, interval=CHECK_MINUTES * 60, first=30, name="watch")
        log.info("Kunlik hisobot %s da, tekshiruv har %s daqiqada", REPORT_TIME, CHECK_MINUTES)
    app.run_polling()


if __name__ == "__main__":
    main()
