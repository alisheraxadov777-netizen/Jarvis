"""CRM statistikasidan Telegram uchun hisobot matni."""
from datetime import date, timedelta
from html import escape

SOURCE_NAMES = {"meta": "Facebook", "instagram": "Instagram", "telegram": "Telegram", "sheets": "Google Sheets",
                "site": "Sayt", "call": "Qo'ng'iroq", "manual": "Qo'lda", "other": "Boshqa"}
CALL_NAMES = {"talked": "gaplashildi", "noanswer": "javob yo'q", "busy": "band",
              "later": "keyinroq", "wrong": "noto'g'ri raqam"}
MAX_MESSAGE = 4096  # Telegram cheklovi


def som(n: float) -> str:
    return f"{round(n):,}".replace(",", " ") + " so'm"


def short(text, limit: int = 60) -> str:
    text = str(text)
    return escape(text if len(text) <= limit else text[:limit - 1] + "…")


def _counts(d: dict, names: dict | None = None) -> str:
    return ", ".join(f"{short((names or {}).get(k, k))} {v}" for k, v in sorted(d.items(), key=lambda x: -x[1]) if v)


def _paren(s: str) -> str:
    return f" ({s})" if s else ""


def change(cur: float, prev: float) -> float | None:
    """Foizdagi o'zgarish; solishtirib bo'lmasa None."""
    return (cur - prev) / prev * 100 if prev else None


def _delta(cur: float, prev: float | None) -> str:
    c = change(cur, prev) if prev else None
    if c is None:
        return ""
    return f" ({'▲' if c > 0 else '▼'}{abs(c):.0f}%)" if round(c) else " (o'zgarmadi)"


def cpl(p: dict) -> float | None:
    return p["spend"]["amount"] / p["leads"]["total"] if p["spend"]["amount"] and p["leads"]["total"] else None


def budget_forecast(p: dict, budget: float) -> str:
    left, per_day = budget - p["monthSpend"], p["spendPerDay"]
    if left <= 0 or not per_day:
        return ""
    days = int(left / per_day)
    return f", shu sur'atda taxminan {days} kunga yetadi" if days else ", shu sur'atda bir kunga ham yetmaydi"


def _budget_line(p: dict, budget: float | None) -> list[str]:
    if not budget:
        return []
    return [f"💳 Oylik byudjet: {som(p['monthSpend'])} / {som(budget)} ({p['monthSpend'] / budget * 100:.0f}%)"
            + budget_forecast(p, budget)]


def _project_block(p: dict, budget: float | None = None) -> list[str]:
    L, sp, prev = p["leads"], p["spend"], p.get("prev")
    lines = [f"🏢 <b>{short(p['name'])}</b>"]
    lines.append(f"🧲 Yangi lidlar: <b>{L['total']}</b>" + (_delta(L["total"], prev["leads"]["total"]) if prev else "")
                 + _paren(_counts(L["bySource"], SOURCE_NAMES)))
    if sp["amount"]:
        usd = f" (${sp['usd']:.0f})" if sp.get("usd") else ""
        lines.append(f"💸 Reklama xarajati: <b>{som(sp['amount'])}</b>{usd}"
                     + (_delta(sp["amount"], prev["spend"]["amount"]) if prev else ""))
        if L["total"]:
            lines.append(f"💰 Lid narxi: <b>{som(cpl(p))}</b>" + (_delta(cpl(p), cpl(prev)) if prev else ""))
    lines += _budget_line(p, budget)
    if L["total"]:
        avg = f", o'rtacha {L['avgFirstContactMin']} daqiqada" if L.get("avgFirstContactMin") is not None else ""
        lines.append(f"☎️ Bog'lanildi: {L['contacted']}/{L['total']}{avg}")
    c = p["calls"]
    if c["total"]:
        lines.append(f"📞 Qo'ng'iroqlar: <b>{c['total']}</b>" + _paren(_counts(c["byUser"])))
        if c["byResult"]:
            lines.append(f"      natijasi: {_counts(c['byResult'], CALL_NAMES)}")
    deal = f" ({som(p['dealSum'])})" if p.get("dealSum") else ""
    lines.append(f"✅ Sotuvlar: <b>{p['won']}</b>{deal}   ❌ Otkaz: {p['lost']}")
    if L["total"]:
        lines.append(f"🎯 Konversiya: <b>{p['won'] / L['total'] * 100:.1f}%</b> (sotuv / yangi lid)")
    return lines


def _campaign_line(p: dict) -> list[str]:
    top = sorted(p["leads"]["byCampaign"].items(), key=lambda x: -x[1]["leads"])[:5]
    return ["📣 Kampaniyalar: " + ", ".join(f"{short(k)} — {v['leads']}" for k, v in top)] if top else []


def _totals(projects: list[dict]) -> list[str]:
    if len(projects) < 2:
        return []
    leads = sum(p["leads"]["total"] for p in projects)
    spend = sum(p["spend"]["amount"] for p in projects)
    won = sum(p["won"] for p in projects)
    conv = f", konversiya {won / leads * 100:.1f}%" if leads else ""
    return ["", f"📈 <b>Jami:</b> {leads} lid, {som(spend)} xarajat, {won} sotuv{conv}"]


def _failed(stats: dict) -> list[str]:
    return [f"❗ {short(f['name'])}: CRM'dan o'qib bo'lmadi, hisobotga kirmadi ({short(f['error'], 200)})"
            for f in stats.get("failed", [])]


def _truncated(p: dict) -> list[str]:
    return ["ℹ️ CRM faqat oxirgi 1000 ta lidni beradi, shuning uchun bu loyihada raqamlar to'liq emas"] \
        if p.get("truncated") else []


def project_alerts(p: dict) -> list[str]:
    out = []
    name = short(p["name"])
    if p["untouchedIds"]:
        out.append(f"⏰ {name}: {len(p['untouchedIds'])} ta lid bilan 30 daqiqadan beri hech kim bog'lanmagan")
    if p["overdueIds"]:
        out.append(f"🔔 {name}: {len(p['overdueIds'])} ta qayta aloqa vaqti o'tib ketgan")
    for e in p["metaErrors"]:
        out.append(f"🚨 {name}: Facebook sahifa «{short(e.get('name') or '')}» xatosi: {short(e.get('last_error') or '', 200)}")
    if p["spend"]["amount"] and p["leads"]["total"] == 0:
        out.append(f"⚠️ {name}: reklamaga pul sarflangan, lekin lid yo'q")
    return out


def build_report(stats: dict, title: str = "Kunlik hisobot", budgets: dict | None = None) -> str:
    day = date.fromisoformat(stats["date"])
    lines = [f"📊 <b>{title} — {day:%d.%m.%Y}</b>"]
    alerts = _failed(stats)
    if not stats["projects"] and not alerts:
        lines += ["", "CRM'da loyiha topilmadi. Jarvis akkaunti loyihalarga qo'shilganini tekshiring."]
    for p in stats["projects"]:
        lines += [""] + _project_block(p, (budgets or {}).get(str(p["id"]))) + _campaign_line(p) + _truncated(p)
        alerts += project_alerts(p)
    lines += _totals(stats["projects"])
    if alerts:
        lines += ["", "<b>Diqqat:</b>"] + alerts
    return "\n".join(lines)


def recommendations(p: dict, budget: float | None = None) -> list[str]:
    """Haftalik raqamlardan oddiy qoidalar bo'yicha tavsiyalar. Kam ma'lumotda xulosa chiqarmaydi."""
    out, L, prev = [], p["leads"], p.get("prev")
    if prev:
        lead_ch = change(L["total"], prev["leads"]["total"])
        if prev["leads"]["total"] >= 10 and lead_ch <= -30:
            out.append(f"Lidlar o'tgan haftadan {-lead_ch:.0f}% kam. Reklama to'xtab qolmaganini va byudjetni tekshiring.")
        now_cpl, old_cpl = cpl(p), cpl(prev)
        if now_cpl and old_cpl and min(L["total"], prev["leads"]["total"]) >= 10:
            c = change(now_cpl, old_cpl)
            if c >= 25:
                out.append(f"Lid narxi {c:.0f}% oshdi. Kreativni yangilang yoki auditoriyani almashtirib ko'ring.")
            elif c <= -20:
                out.append(f"Lid narxi {-c:.0f}% tushdi. Byudjetni asta-sekin (15–20% dan) oshirib ko'rish mumkin.")
    if L["bySource"].get("meta") and not p["spend"]["amount"]:
        out.append("Facebook'dan lid bor, lekin CRM'da reklama xarajati yo'q. Xarajat kiritilmasa, lid narxini hisoblab bo'lmaydi.")
    if L["total"] >= 10 and L["contacted"] / L["total"] < 0.8:
        out.append(f"{L['total'] - L['contacted']} ta yangi lid bilan bog'lanilmagan. Avval shularga qo'ng'iroq qilinsin.")
    if (L.get("avgFirstContactMin") or 0) > 30:
        out.append(f"Birinchi aloqa o'rtacha {L['avgFirstContactMin']} daqiqada. 5–10 daqiqaga tushirishga harakat qiling.")
    if L["total"] >= 20 and p["won"] == 0:
        out.append("Lid ko'p, sotuv yo'q. Lid sifati va operatorlar suhbatini tekshiring.")
    # Kampaniyalar: kamida 5 ta lidi borlari solishtiriladi
    camps = {k: v for k, v in L["byCampaign"].items() if v["leads"] >= 5}
    bad = [k for k, v in camps.items() if v["lost"] / v["leads"] >= 0.6]
    for k in sorted(bad, key=lambda k: -camps[k]["leads"])[:2]:
        v = camps[k]
        out.append(f"«{short(k)}»: {v['leads']} liddan {v['lost']} tasi otkaz. Auditoriya yoki taklifni qayta ko'rib chiqing.")
    good = [k for k, v in camps.items() if v["won"] and k not in bad]
    if len(camps) > 1 and good:
        k = max(good, key=lambda k: camps[k]["won"] / camps[k]["leads"])
        out.append(f"Eng yaxshi kampaniya «{short(k)}»: {camps[k]['leads']} liddan {camps[k]['won']} sotuv. "
                   "Byudjetni shunga ko'proq bering.")
    if budget and p["monthSpend"] >= budget * 0.8:
        out.append(f"Oylik byudjetning {p['monthSpend'] / budget * 100:.0f}% sarflangan{budget_forecast(p, budget)}.")
    return out


def _campaign_table(p: dict) -> list[str]:
    top = sorted(p["leads"]["byCampaign"].items(), key=lambda x: -x[1]["leads"])[:5]
    return ["📣 <b>Kampaniyalar:</b>"] + [
        f"• {short(k)}: {v['leads']} lid, {v['won']} sotuv, {v['lost']} otkaz" for k, v in top] if top else []


def build_weekly(stats: dict, budgets: dict | None = None) -> str:
    start = date.fromisoformat(stats["date"])
    end = start + timedelta(days=6)
    lines = [f"🗓 <b>Haftalik xulosa — {start:%d.%m} – {end:%d.%m.%Y}</b>", "<i>Foizlar oldingi haftaga nisbatan</i>"]
    if not stats["projects"] and not stats.get("failed"):
        lines += ["", "CRM'da loyiha topilmadi. Jarvis akkaunti loyihalarga qo'shilganini tekshiring."]
    for p in stats["projects"]:
        budget = (budgets or {}).get(str(p["id"]))
        lines += [""] + _project_block(p, budget) + _campaign_table(p) + _truncated(p)
        if tips := recommendations(p, budget):
            lines += ["💡 <b>Tavsiyalar:</b>"] + [f"• {t}" for t in tips]
    lines += _totals(stats["projects"])
    if failed := _failed(stats):
        lines += [""] + failed
    return "\n".join(lines)


def split_message(text: str, limit: int = MAX_MESSAGE) -> list[str]:
    """Uzun matnni qator chegarasidan bo'ladi (HTML teglar har doim bitta qator ichida yopiladi)."""
    parts, cur = [], ""
    for line in text.split("\n"):
        if cur and len(cur) + 1 + len(line) > limit:
            parts.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    return parts + [cur] if cur.strip() else parts
