"""CRM statistikasidan Telegram uchun hisobot matni."""
from html import escape

SOURCE_NAMES = {"meta": "Facebook", "instagram": "Instagram", "telegram": "Telegram",
                "site": "Sayt", "call": "Qo'ng'iroq", "manual": "Qo'lda", "other": "Boshqa"}
CALL_NAMES = {"talked": "gaplashildi", "noanswer": "javob yo'q", "busy": "band",
              "later": "keyinroq", "wrong": "noto'g'ri raqam"}


def som(n: float) -> str:
    return f"{round(n):,}".replace(",", " ") + " so'm"


def _project_block(p: dict) -> list[str]:
    L, sp = p["leads"], p["spend"]
    lines = [f"🏢 <b>{escape(p['name'])}</b>"]
    src = ", ".join(f"{SOURCE_NAMES.get(k, k)} {v}" for k, v in sorted(L["bySource"].items(), key=lambda x: -x[1]) if v)
    lines.append(f"🧲 Yangi lidlar: <b>{L['total']}</b>" + (f" ({src})" if src else ""))
    if sp["amount"]:
        usd = f" (${sp['usd']:.0f})" if sp.get("usd") else ""
        lines.append(f"💸 Reklama xarajati: <b>{som(sp['amount'])}</b>{usd}")
        if L["total"]:
            lines.append(f"💰 Lid narxi: <b>{som(sp['amount'] / L['total'])}</b>")
    if L["total"]:
        avg = f", o'rtacha {L['avgFirstContactMin']} daqiqada" if L.get("avgFirstContactMin") is not None else ""
        lines.append(f"☎️ Bog'lanildi: {L['contacted']}/{L['total']}{avg}")
    c = p["calls"]
    if c["total"]:
        ops = ", ".join(f"{escape(k)} {v}" for k, v in sorted(c["byUser"].items(), key=lambda x: -x[1]))
        lines.append(f"📞 Qo'ng'iroqlar: <b>{c['total']}</b>" + (f" ({ops})" if ops else ""))
    deal = f" ({som(p['dealSum'])})" if p.get("dealSum") else ""
    lines.append(f"✅ Sotuvlar: <b>{p['won']}</b>{deal}   ❌ Otkaz: {p['lost']}")
    if L["byCampaign"]:
        top = sorted(L["byCampaign"].items(), key=lambda x: -x[1])[:5]
        lines.append("📣 Kampaniyalar: " + ", ".join(f"{escape(k)} — {v}" for k, v in top))
    return lines


def project_alerts(p: dict) -> list[str]:
    out = []
    name = escape(p["name"])
    if p.get("untouched30m"):
        out.append(f"⏰ {name}: {p['untouched30m']} ta lid bilan 30 daqiqadan beri hech kim bog'lanmagan")
    if p.get("overdueReminders"):
        out.append(f"🔔 {name}: {p['overdueReminders']} ta qayta aloqa vaqti o'tib ketgan")
    for e in p.get("metaErrors", []):
        out.append(f"🚨 {name}: Facebook sahifa «{escape(e.get('name') or '')}» xatosi: {escape(e.get('last_error') or '')}")
    if p["spend"]["amount"] and p["leads"]["total"] == 0:
        out.append(f"⚠️ {name}: reklamaga pul sarflangan, lekin lid yo'q")
    return out


def build_report(stats: dict, title: str = "Kunlik hisobot") -> str:
    y, m, d = stats["date"].split("-")
    lines = [f"📊 <b>{title} — {d}.{m}.{y}</b>"]
    alerts = []
    for p in stats["projects"]:
        lines += [""] + _project_block(p)
        alerts += project_alerts(p)
    if len(stats["projects"]) > 1:
        tl = sum(p["leads"]["total"] for p in stats["projects"])
        ts = sum(p["spend"]["amount"] for p in stats["projects"])
        tw = sum(p["won"] for p in stats["projects"])
        lines += ["", f"📈 <b>Jami:</b> {tl} lid, {som(ts)} xarajat, {tw} sotuv"]
    if alerts:
        lines += ["", "<b>Diqqat:</b>"] + alerts
    return "\n".join(lines)
