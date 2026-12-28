"""Sinov uchun soxta ma'lumot (CRM bilan bir xil ko'rinishda)."""
import random
from datetime import date, timedelta


def _day(day: date, project: int) -> dict:
    rnd = random.Random(day.toordinal() * 10 + project)
    meta, insta = rnd.randint(5, 30), rnd.randint(0, 10)
    calls = rnd.randint(10, 60)
    op1 = rnd.randint(0, calls)
    return {"meta": meta, "instagram": insta, "contacted": rnd.randint((meta + insta) // 2, meta + insta),
            "minutes": rnd.randint(2, 40), "won": rnd.randint(0, 4), "lost": rnd.randint(0, 6),
            "op1": op1, "op2": calls - op1, "spend": rnd.randint(2, 12) * 100000}


def _period(start: date, days: int, project: int) -> dict:
    rows = [_day(start + timedelta(days=i), project) for i in range(days)]
    t = {k: sum(r[k] for r in rows) for k in rows[0]}
    return {
        "leads": {"total": t["meta"] + t["instagram"],
                  "bySource": {"meta": t["meta"], "instagram": t["instagram"]},
                  "byCampaign": {"Demo kampaniya": {"leads": t["meta"], "won": min(t["won"], t["meta"]), "lost": 0}},
                  "contacted": t["contacted"], "avgFirstContactMin": round(t["minutes"] / days)},
        "won": t["won"], "lost": t["lost"], "dealSum": 0,
        "calls": {"total": t["op1"] + t["op2"], "byResult": {}, "byUser": {"Operator 1": t["op1"], "Operator 2": t["op2"]}},
        "spend": {"amount": t["spend"], "usd": 0}, "truncated": False,
    }


async def get_stats(day: date, days: int = 1, with_prev: bool = False) -> dict:
    projects = []
    for i, name in enumerate(["Demo loyiha A", "Demo loyiha B"], 1):
        p = _period(day, days, i)
        if with_prev:
            p["prev"] = _period(day - timedelta(days=days), days, i)
        p.update({"id": i, "name": name, "untouchedIds": ["demo"] * (i - 1), "overdueIds": [], "metaErrors": [],
                  "monthSpend": 4_300_000, "spendPerDay": 350_000, "pace": None})
        projects.append(p)
    return {"date": day.isoformat(), "projects": projects, "failed": []}
