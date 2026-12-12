"""Oqim CRM (Cloudflare Worker) dan kunlik statistika olish. Faqat o'qiydi."""
import os
from datetime import date

import httpx

CRM_URL = os.getenv("CRM_URL", "").rstrip("/")
CRM_KEY = os.getenv("CRM_JARVIS_KEY", "")


async def get_stats(day: date) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            f"{CRM_URL}/api/jarvis/stats",
            params={"date": day.isoformat()},
            headers={"Authorization": f"Bearer {CRM_KEY}"},
        )
    if r.status_code == 401:
        raise RuntimeError("CRM kaliti noto'g'ri (CRM_JARVIS_KEY)")
    if r.status_code == 404:
        raise RuntimeError("CRM'da Jarvis manzili yoqilmagan (JARVIS_KEY sozlanmagan yoki yangi kod joylanmagan)")
    r.raise_for_status()
    return r.json()
