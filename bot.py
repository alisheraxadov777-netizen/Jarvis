"""Jarvis — targetolog uchun Telegram yordamchi (Oqim CRM nazorati)."""
import logging
import os
import re
import sys
from datetime import date, datetime, time, timedelta
from html import escape
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

from telegram import Update  # noqa: E402
from telegram.constants import ParseMode  # noqa: E402
from telegram.ext import Application, CommandHandler, ContextTypes  # noqa: E402

import alerts  # noqa: E402
import storage  # noqa: E402
from report import build_report, build_weekly, short, som, split_message  # noqa: E402

if os.getenv("CRM_URL"):
    from sources import crm as source
else:
    from sources import demo as source


def setting(name: str, default: str, parse):
    """.env dagi qiymat; bo'sh bo'lsa standart, noto'g'ri bo'lsa tushunarli xato."""
    value = (os.getenv(name) or default).strip()
    try:
        return parse(value) if value else None
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(f".env faylida {name} noto'g'ri: {value!r} ({e})")


def percent(value: str) -> int:
    n = int(value)
    if not 1 <= n <= 99:
        raise ValueError("1 dan 99 gacha bo'lsin")
    return n


def minutes(value: str) -> int:
    n = int(value)
    if n < 1:
        raise ValueError("kamida 1 bo'lsin")
    return n


TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OWNER = setting("OWNER_CHAT_ID", "", int)
TZ = setting("TIMEZONE", "Asia/Tashkent", ZoneInfo)
REPORT_TIME = setting("REPORT_TIME", "09:00", lambda v: time(*map(int, v.split(":"))))
CHECK_MINUTES = setting("CHECK_MINUTES", "15", minutes)
BUDGET_WARN = setting("BUDGET_WARN_PERCENT", "80", percent)
LEAD_DROP = setting("LEAD_DROP_PERCENT", "50", percent)
FAILS_BEFORE_ALERT = 3  # CRM ketma-ket shuncha marta javob bermasa, xabar beriladi

COMMANDS = [("bugun", "bugungi holat"), ("kecha", "kechagi hisobot"), ("hafta", "haftalik xulosa va tavsiyalar"),
            ("byudjet", "oylik reklama byudjetini ko'rish va belgilash")]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
# httpx har so'rov manzilini yozadi, Telegram manzilida esa bot tokeni bor
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)  # aks holda har daqiqada ikki qator yozadi
log = logging.getLogger("jarvis")


def now() -> datetime:
    return datetime.now(TZ)


def is_owner(update: Update) -> bool:
    return OWNER is not None and update.effective_chat.id == OWNER


def last_monday(today: date) -> date:
    """Oxirgi to'liq (dushanba–yakshanba) haftaning dushanbasi."""
    return today - timedelta(days=today.weekday() + 7)


async def daily_text(day: date, title: str) -> str:
    return build_report(await source.get_stats(day), title, storage.load().get("budgets"))


async def weekly_text(today: date) -> str:
    stats = await source.get_stats(last_monday(today), days=7, with_prev=True)
    return build_weekly(stats, storage.load().get("budgets"))


async def send(bot, text: str):
    for part in split_message(text):
        await bot.send_message(OWNER, part, parse_mode=ParseMode.HTML)


async def answer(context: ContextTypes.DEFAULT_TYPE, make_text):
    """Buyruqqa javob; CRM ishlamasa, xatoni egasiga aytadi."""
    try:
        text = await make_text
    except Exception as e:  # noqa: BLE001
        log.exception("Hisobot xatosi")
        text = crm_error(e)
    await send(context.bot, text)


def crm_error(e: Exception) -> str:
    return f"❗ CRM'dan ma'lumot olib bo'lmadi: {escape(str(e) or type(e).__name__)}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    setup = "" if is_owner(update) else "Uni .env faylidagi OWNER_CHAT_ID ga yozing.\n"
    await update.effective_message.reply_text(
        f"Salom! Men Jarvis 🤖\nSizning chat ID: {update.effective_chat.id}\n{setup}\n"
        "Buyruqlar:\n" + "\n".join(f"/{c} — {d}" for c, d in COMMANDS)
        + ("" if os.getenv("CRM_URL") else "\n\n(Hozir demo ma'lumot ko'rsatilmoqda)")
    )


async def today_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        await answer(context, daily_text(now().date(), "Bugungi holat"))


async def yesterday_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        await answer(context, daily_text(now().date() - timedelta(days=1), "Kunlik hisobot"))


async def week_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        await answer(context, weekly_text(now().date()))


def parse_amount(text: str) -> int | None:
    """'5000000', '5 000 000', '5mln', '1,5 mln', '800 ming' -> so'm."""
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)(mln|ming)?(?:so'm|som)?", re.sub(r"\s+", "", text.lower()))
    if not m:
        return None
    number, unit = m[1], m[2]
    if not unit:
        return int(number) if number.isdigit() else None
    return round(float(number.replace(",", ".")) * {"mln": 1_000_000, "ming": 1000}[unit])


async def budget_text(args: list[str]) -> str:
    stats = await source.get_stats(now().date())
    projects = {str(p["id"]): p for p in stats["projects"]}
    note = ""
    if args:
        pid, amount = args[0], parse_amount(" ".join(args[1:]))
        if pid not in projects or amount is None:
            note = "❗ Tushunmadim. Loyiha raqami va summani yozing.\n\n"
        else:
            storage.save(alerts.set_budget(storage.load(), pid, amount))
            note = f"✅ {short(projects[pid]['name'])}: " + (
                f"oylik byudjet {som(amount)}" if amount else "byudjet o'chirildi") + "\n\n"
    budgets = storage.load().get("budgets", {})
    lines = [note + "💳 <b>Oylik reklama byudjetlari</b>"]
    for pid, p in projects.items():
        b = budgets.get(pid)
        state = f"{som(p['monthSpend'])} / {som(b)} ({p['monthSpend'] / b * 100:.0f}%)" if b else "belgilanmagan"
        lines.append(f"{pid}. {short(p['name'])}: {state}")
    example = next(iter(projects), "1")
    lines += ["", f"Belgilash: <code>/byudjet {example} 5 mln</code>", f"O'chirish: <code>/byudjet {example} 0</code>"]
    return "\n".join(lines)


async def budget_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        await answer(context, budget_text(context.args or []))


async def reports_job(context: ContextTypes.DEFAULT_TYPE):
    """Har daqiqada: vaqti kelgan va hali yuborilmagan hisobot bormi? Bot o'sha paytda o'chiq bo'lsa yoki
    CRM javob bermasa, hisobot yo'qolmaydi — keyinroq yuboriladi."""
    t = now()
    today = t.date()
    this_monday = today - timedelta(days=today.weekday())
    state = storage.load()
    if "lastWeekly" not in state and today != this_monday:
        # Bot hafta o'rtasida birinchi marta yoqildi: xulosa keyingi dushanbadan boshlanadi
        state["lastWeekly"] = this_monday.isoformat()
        storage.save(state)
    due_time = t.time() >= REPORT_TIME
    jobs = []
    if due_time and state.get("lastDaily") != today.isoformat():
        jobs.append(("lastDaily", today, lambda: daily_text(today - timedelta(days=1), "Kunlik hisobot")))
    if (due_time or today != this_monday) and state.get("lastWeekly") != this_monday.isoformat():
        jobs.append(("lastWeekly", this_monday, lambda: weekly_text(today)))

    retry_at = context.bot_data.get("reportRetryAt")
    if not jobs or (retry_at and t < retry_at):
        return
    for key, mark, make_text in jobs:
        try:
            text = await make_text()
        except Exception as e:  # noqa: BLE001
            log.exception("Hisobot xatosi")
            context.bot_data["reportRetryAt"] = t + timedelta(minutes=10)
            if context.bot_data.get("reportErrorDay") != today:
                context.bot_data["reportErrorDay"] = today
                await send(context.bot, crm_error(e) + "\nHisobotni har 10 daqiqada qayta yuborib ko'raman.")
            return
        await send(context.bot, text)
        # Holat qayta o'qiladi: hisobot tayyorlanayotganda /byudjet uni o'zgartirgan bo'lishi mumkin
        storage.save({**storage.load(), key: mark.isoformat()})


async def watch_job(context: ContextTypes.DEFAULT_TYPE):
    """Har bir necha daqiqada CRM'ni tekshiradi; faqat YANGI muammo paydo bo'lsa xabar beradi."""
    data = context.bot_data
    try:
        stats = await source.get_stats(now().date())
    except Exception as e:  # noqa: BLE001
        log.warning("Tekshiruv xatosi: %s", e)
        data["fails"] = data.get("fails", 0) + 1
        if data["fails"] == FAILS_BEFORE_ALERT:
            await send(context.bot, crm_error(e) + "\nCRM tiklanguncha alertlar ishlamaydi.")
        return
    if data.pop("fails", 0) >= FAILS_BEFORE_ALERT:
        await send(context.bot, "✅ CRM bilan aloqa tiklandi, alertlar yana ishlayapti.")

    before = storage.load()
    msgs, after = alerts.check(stats, before, now(), BUDGET_WARN, LEAD_DROP)
    if msgs:
        await send(context.bot, "<b>Jarvis ogohlantiradi:</b>\n" + "\n".join(msgs))
    # Faqat yuborilgach saqlanadi: Telegram xato bersa, alert keyingi tekshiruvda qayta ketadi.
    # Yuborish paytida /byudjet o'zgargan bo'lsa, o'sha o'zgarish ustun turadi.
    latest = storage.load()
    if latest.get("budgets") == before.get("budgets"):
        latest["fired"] = after["fired"]
    storage.save({**latest, "watch": after["watch"]})


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.error("Kutilmagan xato", exc_info=context.error)


async def post_init(app: Application):
    await app.bot.set_my_commands(COMMANDS)


def main():
    if not TOKEN:
        sys.exit(".env faylida TELEGRAM_BOT_TOKEN to'ldirilmagan (README, 2-bo'lim)")
    app = Application.builder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bugun", today_cmd))
    app.add_handler(CommandHandler("kecha", yesterday_cmd))
    app.add_handler(CommandHandler("hafta", week_cmd))
    app.add_handler(CommandHandler("byudjet", budget_cmd))
    app.add_error_handler(on_error)
    if OWNER:
        app.job_queue.run_repeating(reports_job, interval=60, first=5, name="reports")
        app.job_queue.run_repeating(watch_job, interval=CHECK_MINUTES * 60, first=30, name="watch")
        log.info("Hisobot vaqti %s, tekshiruv har %s daqiqada", REPORT_TIME, CHECK_MINUTES)
    else:
        log.warning("OWNER_CHAT_ID bo'sh: hisobot va alertlar yuborilmaydi. Botga /start yozib, ID ni oling")
    app.run_polling()


if __name__ == "__main__":
    main()
