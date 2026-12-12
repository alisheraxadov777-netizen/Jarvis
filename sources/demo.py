"""Sinov uchun soxta ma'lumot (CRM bilan bir xil ko'rinishda)."""
import random
from datetime import date


async def get_stats(day: date) -> dict:
    rnd = random.Random(day.toordinal())
    projects = []
    for i, name in enumerate(["Demo loyiha A", "Demo loyiha B"], 1):
        meta, insta = rnd.randint(5, 30), rnd.randint(0, 10)
        total = meta + insta
        contacted = rnd.randint(total // 2, total)
        projects.append({
            "id": i, "name": name,
            "leads": {"total": total, "bySource": {"meta": meta, "instagram": insta},
                      "byCampaign": {}, "byStage": {}, "contacted": contacted,
                      "avgFirstContactMin": rnd.randint(2, 40)},
            "won": rnd.randint(0, 4), "lost": rnd.randint(0, 6),
            "calls": {"total": rnd.randint(10, 60), "byResult": {}, "byUser": {"Operator 1": rnd.randint(5, 30)}},
            "spend": {"amount": rnd.randint(2, 12) * 100000, "usd": 0, "bySource": {}},
            "pipeline": {}, "untouched30m": rnd.randint(0, 3), "overdueReminders": rnd.randint(0, 2),
            "metaErrors": [],
        })
    return {"date": day.isoformat(), "projects": projects}
