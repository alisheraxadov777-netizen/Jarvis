"""Oqim CRM'dan kunlik statistika. Bot alohida "Jarvis" akkaunti bilan o'zi kiradi va faqat o'qiydi.
CRM kodiga hech qanday o'zgartirish kerak emas."""
import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

CRM_URL = os.getenv("CRM_URL", "").rstrip("/")
CRM_EMAIL = os.getenv("CRM_EMAIL", "")
CRM_PASSWORD = os.getenv("CRM_PASSWORD", "")
TZ_OFFSET = timedelta(hours=5)  # Toshkent
COOKIE_FILE = Path(__file__).resolve().parent.parent / ".crm_session"

_client: httpx.AsyncClient | None = None


def _load_cookies(client):
    try:
        for k, v in json.loads(COOKIE_FILE.read_text()).items():
            client.cookies.set(k, v)
    except (OSError, ValueError):
        pass


async def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(base_url=CRM_URL, timeout=60)
        _load_cookies(_client)
    return _client


async def _login(client):
    r = await client.post("/api/login", json={"email": CRM_EMAIL, "password": CRM_PASSWORD})
    if r.status_code == 401:
        raise RuntimeError("CRM'ga kirib bo'lmadi: CRM_EMAIL yoki CRM_PASSWORD noto'g'ri")
    if r.status_code == 429:
        raise RuntimeError("CRM: juda ko'p kirish urinishlari, 15 daqiqadan keyin qayta uriniladi")
    r.raise_for_status()
    COOKIE_FILE.write_text(json.dumps(dict(client.cookies.items())))


async def _get(path: str):
    client = await _get_client()
    r = await client.get(path)
    if r.status_code == 401:
        await _login(client)
        r = await client.get(path)
    r.raise_for_status()
    return r.json()


def _project_stats(st: dict, start_ms: int, end_ms: int, date_str: str, now_ms: int) -> dict:
    stages = st["config"]["stages"]
    st_name = {s["id"]: s["name"] for s in stages}
    kind_of = {s["name"]: s["kind"] for s in stages}
    active_ids = {s["id"] for s in stages if s["kind"] == "active"}
    users = {t["id"]: t["name"] for t in st.get("team", [])}

    by_source, by_campaign, by_stage, pipeline = {}, {}, {}, {}
    total = contacted = 0
    first_min = 0.0
    won = lost = untouched = overdue = 0
    deal_sum = 0
    calls = {"total": 0, "byResult": {}, "byUser": {}}

    for l in st["leads"]:
        if l.get("deleted"):
            continue
        sn = st_name.get(l["stageId"], "?")
        pipeline[sn] = pipeline.get(sn, 0) + 1
        if start_ms <= l["createdAt"] < end_ms:
            total += 1
            by_source[l["source"]] = by_source.get(l["source"], 0) + 1
            camp = l.get("campaignName") or (l.get("formAnswers") or {}).get("utm_campaign")
            if camp:
                by_campaign[camp] = by_campaign.get(camp, 0) + 1
            by_stage[sn] = by_stage.get(sn, 0) + 1
            if l.get("firstContactAt"):
                contacted += 1
                first_min += (l["firstContactAt"] - l["createdAt"]) / 60000
        if l["stageId"] in active_ids and not l.get("firstContactAt") and l["createdAt"] < now_ms - 30 * 60000:
            untouched += 1
        if l.get("remindAt") and not l.get("remindDone") and l["remindAt"] < now_ms:
            overdue += 1
        for e in l.get("log") or []:
            if not (start_ms <= (e.get("at") or 0) < end_ms):
                continue
            d = e.get("d") or {}
            if e.get("t") == "stage":
                k = kind_of.get(d.get("to"))
                if k == "won":
                    won += 1
                    deal_sum += l.get("dealAmount") or 0
                elif k == "lost":
                    lost += 1
            elif e.get("t") == "call":
                calls["total"] += 1
                calls["byResult"][d.get("r")] = calls["byResult"].get(d.get("r"), 0) + 1
                who = users.get(str(e.get("by")), str(e.get("by")))
                calls["byUser"][who] = calls["byUser"].get(who, 0) + 1

    spend = {"amount": 0, "usd": 0, "bySource": {}}
    for s in st.get("spend", []):
        if s.get("date") == date_str:
            spend["amount"] += s.get("amount") or 0
            spend["usd"] += s.get("usd") or 0
            spend["bySource"][s["source"]] = spend["bySource"].get(s["source"], 0) + (s.get("amount") or 0)

    return {
        "name": st["config"]["name"],
        "leads": {"total": total, "bySource": by_source, "byCampaign": by_campaign, "byStage": by_stage,
                  "contacted": contacted, "avgFirstContactMin": round(first_min / contacted) if contacted else None},
        "won": won, "lost": lost, "dealSum": deal_sum, "calls": calls, "spend": spend, "pipeline": pipeline,
        "untouched30m": untouched, "overdueReminders": overdue,
        "metaErrors": st.get("metaAlerts", []),
    }


async def get_stats(day: date) -> dict:
    start = datetime(day.year, day.month, day.day, tzinfo=timezone.utc) - TZ_OFFSET
    start_ms = int(start.timestamp() * 1000)
    end_ms = start_ms + 86_400_000
    now_ms = int(time.time() * 1000)
    me = await _get("/api/me")
    projects = []
    for p in me.get("projects", []):
        st = await _get(f"/api/p/{p['id']}/state")
        ps = _project_stats(st, start_ms, end_ms, day.isoformat(), now_ms)
        ps["id"] = p["id"]
        projects.append(ps)
    return {"date": day.isoformat(), "projects": projects}
