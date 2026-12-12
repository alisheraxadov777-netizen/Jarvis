"""Sinov uchun soxta ma'lumot. Keyin Meta Ads / CRM manbasi bilan almashtiriladi."""
import random
from datetime import date


def get_daily_stats(day: date) -> list[dict]:
    random.seed(day.toordinal())
    campaigns = []
    for name in ["Mijoz A — Lid forma", "Mijoz B — Instagram", "Mijoz C — Retarget"]:
        spend = round(random.uniform(10, 60), 2)
        leads = random.randint(2, 25)
        clicks = random.randint(80, 600)
        impressions = clicks * random.randint(40, 90)
        campaigns.append({
            "name": name, "spend": spend, "leads": leads,
            "clicks": clicks, "impressions": impressions,
            "sales": random.randint(0, max(1, leads // 4)),
        })
    return campaigns
