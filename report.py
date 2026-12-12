from datetime import date


def _cpl(spend, leads):
    return spend / leads if leads else None


def build_report(day: date, campaigns: list[dict]) -> str:
    total_spend = sum(c["spend"] for c in campaigns)
    total_leads = sum(c["leads"] for c in campaigns)
    total_sales = sum(c.get("sales", 0) for c in campaigns)
    clicks = sum(c["clicks"] for c in campaigns)
    impr = sum(c["impressions"] for c in campaigns)
    cpl = _cpl(total_spend, total_leads)
    ctr = clicks / impr * 100 if impr else 0

    lines = [
        f"📊 <b>Kunlik hisobot — {day:%d.%m.%Y}</b>",
        "",
        f"💸 Sarf: <b>${total_spend:.2f}</b>",
        f"🧲 Lidlar: <b>{total_leads}</b>",
        f"💰 Lid narxi (CPL): <b>{'$%.2f' % cpl if cpl else '—'}</b>",
        f"👆 CTR: <b>{ctr:.2f}%</b>",
        f"🤝 Sotuvlar: <b>{total_sales}</b>",
        "",
        "<b>Kampaniyalar bo'yicha:</b>",
    ]
    for c in sorted(campaigns, key=lambda c: c["spend"], reverse=True):
        c_cpl = _cpl(c["spend"], c["leads"])
        lines.append(
            f"• {c['name']}: ${c['spend']:.2f} | {c['leads']} lid | "
            f"CPL {'$%.2f' % c_cpl if c_cpl else '—'}"
        )
    return "\n".join(lines)


def find_alerts(campaigns: list[dict], cpl_limit: float) -> list[str]:
    alerts = []
    for c in campaigns:
        c_cpl = _cpl(c["spend"], c["leads"])
        if c["spend"] > 0 and c["leads"] == 0:
            alerts.append(f"⚠️ {c['name']}: ${c['spend']:.2f} sarflandi, lekin lid yo'q!")
        elif c_cpl and c_cpl > cpl_limit:
            alerts.append(f"⚠️ {c['name']}: lid narxi ${c_cpl:.2f} (chegara ${cpl_limit:.2f})")
    return alerts
