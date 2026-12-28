"""Tezkor alertlar: faqat YANGI muammo haqida bir marta xabar beradi."""
from datetime import datetime
from html import escape

from report import budget_forecast, som

NO_LEADS_HOUR = 12  # "pul ketdi, lid yo'q" tekshiruvi tushdan keyin boshlanadi


def lead_drop(pace: dict | None, drop_percent: int) -> bool:
    """Bugungi lidlar odatdagidan keskin kammi? Kichik sonlarda tasodifiy tebranishga alert bermaydi."""
    if not pace:
        return False
    today, usual = pace["today"], pace["usual"]
    if today == 0:
        return usual >= 5
    return usual >= 10 and today <= usual * (100 - drop_percent) / 100


def check(stats: dict, state: dict, now: datetime, warn_percent: int = 80, drop_percent: int = 50):
    """(xabarlar, yangi_holat) qaytaradi. Kirgan state o'zgartirilmaydi: xabar yuborilgach saqlanadi."""
    today, month = now.date().isoformat(), now.strftime("%Y-%m")
    prev = state.get("watch")
    # CRM'dan o'qilmay qolgan loyihaning eski holati saqlanadi, aks holda keyin takror alert ketadi.
    watch = dict(prev or {})
    # Kunlik va oylik belgilardan eskirganlari tashlanadi
    fired = {k: v for k, v in state.get("fired", {}).items() if v in (today, month)}
    budgets = state.get("budgets", {})
    msgs = []

    for p in stats["projects"]:
        name, pid = escape(p["name"]), str(p["id"])
        cur = {"u": p["untouchedIds"], "o": p["overdueIds"],
               "e": [f"{e.get('name') or 'sahifa'}: {e.get('last_error') or ''}" for e in p["metaErrors"]]}
        watch[pid] = cur
        if prev is not None:  # eng birinchi tekshiruvda bu uchtasi faqat eslab qolinadi
            old = prev.get(pid, {"u": [], "o": [], "e": []})
            if n := len(set(cur["u"]) - set(old["u"])):
                msgs.append(f"⏰ {name}: yana {n} ta lid 30 daqiqadan beri javobsiz (jami {len(cur['u'])})")
            if n := len(set(cur["o"]) - set(old["o"])):
                msgs.append(f"🔔 {name}: yana {n} ta qayta aloqa vaqti o'tib ketdi (jami {len(cur['o'])})")
            for e in sorted(set(cur["e"]) - set(old["e"])):
                msgs.append(f"🚨 {name}: Facebook ulanishida xato — {escape(e)}")

        pace = p.get("pace")
        no_leads = p["spend"]["amount"] and p["leads"]["total"] == 0 and now.hour >= NO_LEADS_HOUR
        if f"leads:{pid}" not in fired:
            if lead_drop(pace, drop_percent):
                msgs.append(f"📉 {name}: lidlar keskin kamaydi — bugun shu vaqtgacha {pace['today']} ta, "
                            f"odatda {pace['usual']:g} ta")
                fired[f"leads:{pid}"] = today
            elif no_leads:
                msgs.append(f"⚠️ {name}: bugun reklamaga {som(p['spend']['amount'])} sarflandi, lekin lid yo'q")
                fired[f"leads:{pid}"] = today

        budget = budgets.get(pid)
        if budget:
            used = p["monthSpend"] / budget * 100
            left = budget - p["monthSpend"]
            if used >= 100 and f"budget100:{pid}" not in fired:
                over = f" ({som(-left)} oshib ketdi)" if left < 0 else ""
                msgs.append(f"🛑 {name}: oylik reklama byudjeti tugadi{over}. "
                            f"Sarf {som(p['monthSpend'])}, byudjet {som(budget)}")
                fired[f"budget100:{pid}"] = fired[f"budget:{pid}"] = month
            elif warn_percent <= used < 100 and f"budget:{pid}" not in fired:
                msgs.append(f"💳 {name}: oylik byudjetning {used:.0f}% sarflandi, {som(left)} qoldi"
                            + budget_forecast(p, budget))
                fired[f"budget:{pid}"] = month

    return msgs, {**state, "watch": watch, "fired": fired}


def set_budget(state: dict, pid: str, amount: int) -> dict:
    """Byudjetni yozadi (0 — o'chiradi) va shu loyihaning byudjet alertini qaytadan yoqadi."""
    budgets = {k: v for k, v in state.get("budgets", {}).items() if k != pid}
    if amount:
        budgets[pid] = amount
    fired = {k: v for k, v in state.get("fired", {}).items() if k not in (f"budget:{pid}", f"budget100:{pid}")}
    return {**state, "budgets": budgets, "fired": fired}
