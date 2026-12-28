"""Oqim CRM'dan kunlik statistika. Bot alohida "Jarvis" akkaunti bilan o'zi kiradi va faqat o'qiydi.
CRM kodiga hech qanday o'zgartirish kerak emas."""
import asyncio
import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import httpx

CRM_URL = os.getenv("CRM_URL", "").rstrip("/")
CRM_EMAIL = os.getenv("CRM_EMAIL", "")
CRM_PASSWORD = os.getenv("CRM_PASSWORD", "")
TZ = ZoneInfo(os.getenv("TIMEZONE") or "Asia/Tashkent")
COOKIE_FILE = Path(__file__).resolve().parent.parent / ".crm_session"
LEADS_LIMIT = 1000  # CRM /state eng ko'pi bilan shuncha (eng yangi) lid qaytaradi

log = logging.getLogger("jarvis")

_client: httpx.AsyncClient | None = None
_login_lock = asyncio.Lock()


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
    if not (CRM_EMAIL and CRM_PASSWORD):
        raise RuntimeError(".env faylida CRM_EMAIL va CRM_PASSWORD to'ldirilmagan")
    # Eski sessiya cookie'si qolsa, yangisi bilan to'qnashadi (httpx.CookieConflict)
    client.cookies.clear()
    r = await client.post("/api/login", json={"email": CRM_EMAIL, "password": CRM_PASSWORD})
    if r.status_code == 401:
        raise RuntimeError("CRM'ga kirib bo'lmadi: CRM_EMAIL yoki CRM_PASSWORD noto'g'ri")
    if r.status_code == 429:
        raise RuntimeError("CRM: juda ko'p kirish urinishlari, 15 daqiqadan keyin qayta uriniladi")
    r.raise_for_status()
    COOKIE_FILE.write_text(json.dumps(dict(client.cookies.items())))
    COOKIE_FILE.chmod(0o600)


async def _get(path: str):
    client = await _get_client()
    r = await client.get(path)
    if r.status_code == 401:
        async with _login_lock:
            r = await client.get(path)  # kutib turganimizda boshqa so'rov kirib bo'lgan bo'lishi mumkin
            if r.status_code == 401:
                await _login(client)
                r = await client.get(path)
    r.raise_for_status()
    return r.json()


def _ms(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=TZ).timestamp() * 1000)


def _outcome(lead: dict, start_ms: int, end_ms: int, kind_of_name: dict, kind_of_id: dict) -> str | None:
    """Lid shu davrda sotuvmi yoki otkaz. Bosqich bir necha marta o'zgarsa ham bir marta sanaladi."""
    result = None
    events = [e for e in lead.get("log") or [] if e.get("t") == "stage"]
    for e in events:
        if not (start_ms <= (e.get("at") or 0) < end_ms):
            continue
        kind = kind_of_name.get((e.get("d") or {}).get("to"))
        if kind is None and e is events[-1]:  # bosqich keyin qayta nomlangan
            kind = kind_of_id.get(lead["stageId"])
        if kind in ("won", "lost"):
            result = kind
    return result


def _period(st: dict, start: date, days: int) -> dict:
    """[start, start + days) davri uchun ko'rsatkichlar."""
    start_ms, end_ms = _ms(start), _ms(start + timedelta(days=days))
    stages = st["config"]["stages"]
    kind_of_name = {s["name"]: s["kind"] for s in stages}
    kind_of_id = {s["id"]: s["kind"] for s in stages}
    users = {str(t["id"]): t["name"] for t in st.get("team") or []}

    by_source, by_campaign = {}, {}
    total = contacted = won = lost = deal_sum = 0
    first_min = 0.0
    calls = {"total": 0, "byResult": {}, "byUser": {}}

    for l in st["leads"]:
        if l.get("deleted"):
            continue
        if start_ms <= l["createdAt"] < end_ms:
            total += 1
            src = l.get("source") or "other"
            by_source[src] = by_source.get(src, 0) + 1
            camp = l.get("campaignName") or (l.get("formAnswers") or {}).get("utm_campaign")
            if camp:
                c = by_campaign.setdefault(str(camp), {"leads": 0, "won": 0, "lost": 0})
                c["leads"] += 1
                kind = kind_of_id.get(l["stageId"])
                if kind in ("won", "lost"):
                    c[kind] += 1
            if l.get("firstContactAt"):
                contacted += 1
                first_min += (l["firstContactAt"] - l["createdAt"]) / 60000
        result = _outcome(l, start_ms, end_ms, kind_of_name, kind_of_id)
        if result == "won":
            won += 1
            deal_sum += l.get("dealAmount") or 0
        elif result == "lost":
            lost += 1
        for e in l.get("log") or []:
            if e.get("t") == "call" and start_ms <= (e.get("at") or 0) < end_ms:
                calls["total"] += 1
                res = (e.get("d") or {}).get("r") or "other"
                calls["byResult"][res] = calls["byResult"].get(res, 0) + 1
                who = users.get(str(e.get("by")), "Noma'lum")
                calls["byUser"][who] = calls["byUser"].get(who, 0) + 1

    first, last = start.isoformat(), (start + timedelta(days=days - 1)).isoformat()
    spend = {"amount": 0, "usd": 0}
    for s in st.get("spend") or []:
        if first <= (s.get("date") or "") <= last:
            spend["amount"] += s.get("amount") or 0
            spend["usd"] += s.get("usd") or 0

    oldest = _oldest(st)
    return {
        "leads": {"total": total, "bySource": by_source, "byCampaign": by_campaign, "contacted": contacted,
                  "avgFirstContactMin": round(first_min / contacted) if contacted else None},
        "won": won, "lost": lost, "dealSum": deal_sum, "calls": calls, "spend": spend,
        "truncated": oldest is not None and oldest > start_ms,
    }


def _oldest(st: dict) -> int | None:
    """Ro'yxat LEADS_LIMIT da kesilgan bo'lsa, undagi eng eski lid vaqti; to'liq bo'lsa None."""
    return min(l["createdAt"] for l in st["leads"]) if len(st["leads"]) >= LEADS_LIMIT else None


def _pace(st: dict, now: datetime) -> dict | None:
    """Bugun shu vaqtgacha kelgan lidlar va oldingi 7 kunda shu vaqtgacha odatda kelgani (mediana)."""
    created, oldest = [l["createdAt"] for l in st["leads"] if not l.get("deleted")], _oldest(st)
    elapsed = int(now.timestamp() * 1000) - _ms(now.date())

    def count(day: date) -> int:
        return sum(_ms(day) <= c < _ms(day) + elapsed for c in created)

    days = [now.date() - timedelta(days=i) for i in range(1, 8)]
    days = [d for d in days if oldest is None or _ms(d) >= oldest]
    if len(days) < 3:
        return None
    return {"today": count(now.date()), "usual": median(count(d) for d in days)}


def project_stats(st: dict, start: date, days: int, with_prev: bool, now: datetime) -> dict:
    now_ms, today = int(now.timestamp() * 1000), now.date()
    active = {s["id"] for s in st["config"]["stages"] if s["kind"] == "active"}
    leads = [l for l in st["leads"] if not l.get("deleted")]
    p = _period(st, start, days)
    if with_prev:
        prev = _period(st, start - timedelta(days=days), days)
        p["prev"] = None if prev["truncated"] else prev

    def spent(first: date, last: date) -> float:
        return sum(s.get("amount") or 0 for s in st.get("spend") or []
                   if first.isoformat() <= (s.get("date") or "") <= last.isoformat())

    p.update({
        "name": st["config"]["name"],
        # Quyidagilar davrga bog'liq emas, hozirgi holat
        "untouchedIds": [l["id"] for l in leads if l["stageId"] in active and not l.get("firstContactAt")
                         and l["createdAt"] < now_ms - 30 * 60000],
        "overdueIds": [l["id"] for l in leads if l.get("remindAt") and not l.get("remindDone") and l["remindAt"] < now_ms],
        "metaErrors": st.get("metaAlerts") or [],
        "monthSpend": spent(today.replace(day=1), today),
        "spendPerDay": spent(today - timedelta(days=7), today - timedelta(days=1)) / 7,
        "pace": _pace(st, now),
    })
    return p


async def get_stats(day: date, days: int = 1, with_prev: bool = False) -> dict:
    """day dan boshlab days kunlik statistika. Bitta loyiha o'qilmasa, qolganlari baribir qaytadi."""
    now = datetime.fromtimestamp(time.time(), TZ)
    me = await _get("/api/me")
    projects, failed = [], []
    for p in me.get("projects") or []:
        try:
            ps = project_stats(await _get(f"/api/p/{p['id']}/state"), day, days, with_prev, now)
        except Exception as e:  # noqa: BLE001
            log.exception("Loyiha o'qilmadi: %s", p["id"])
            failed.append({"id": p["id"], "name": p.get("name") or str(p["id"]), "error": str(e) or type(e).__name__})
            continue
        ps["id"] = p["id"]
        projects.append(ps)
    if failed and not projects:
        raise RuntimeError(failed[0]["error"])
    return {"date": day.isoformat(), "projects": projects, "failed": failed}
