import asyncio
import json
from datetime import date, datetime, timedelta

import httpx
import pytest

from sources import crm

NOW = datetime(2026, 12, 28, 15, 0, tzinfo=crm.TZ)
STAGES = [{"id": "n", "name": "Yangi", "kind": "active"}, {"id": "w", "name": "Sotildi", "kind": "won"},
          {"id": "x", "name": "Otkaz", "kind": "lost"}]


def ms(*a):
    return int(datetime(*a, tzinfo=crm.TZ).timestamp() * 1000)


def lead(i, at, stage="n", **kw):
    return {"id": str(i), "createdAt": at, "stageId": stage, "source": "meta", "log": [], **kw}


def state(leads, spend=()):
    return {"config": {"name": "P", "stages": STAGES}, "leads": leads, "spend": list(spend),
            "team": [{"id": "7", "name": "Ali"}], "metaAlerts": []}


def stage(at, to):
    return {"t": "stage", "at": at, "d": {"to": to}}


def run(st, day=date(2026, 12, 28), days=1, prev=False):
    return crm.project_stats(st, day, days, prev, NOW)


def test_day_boundaries_are_local():
    st = state([lead(1, ms(2026, 12, 28, 0, 0)), lead(2, ms(2026, 12, 27, 23, 59)), lead(3, ms(2026, 12, 29, 0, 0))])
    assert run(st)["leads"]["total"] == 1


def test_sale_is_counted_once_and_correction_wins():
    t = ms(2026, 12, 28, 10)
    twice = lead(1, t, "w", log=[stage(t, "Sotildi"), stage(t + 1, "Yangi"), stage(t + 2, "Sotildi")], dealAmount=100)
    fixed = lead(2, t, "x", log=[stage(t, "Sotildi"), stage(t + 1, "Otkaz")])
    p = run(state([twice, fixed]))
    assert (p["won"], p["lost"], p["dealSum"]) == (1, 1, 100)


def test_renamed_stage_still_counts():
    t = ms(2026, 12, 28, 10)
    assert run(state([lead(1, t, "w", log=[stage(t, "Eski nom")])]))["won"] == 1


def test_odd_data_does_not_crash():
    t = ms(2026, 12, 28, 10)
    p = run(state([lead(1, t, source=None, formAnswers={"utm_campaign": ["a"]},
                        log=[{"t": "call", "at": t, "by": None}, {"t": "stage", "at": t}])]))
    assert p["leads"]["bySource"] == {"other": 1}
    assert p["calls"]["byUser"] == {"Noma'lum": 1}


def test_spend_periods():
    st = state([], [{"date": "2026-12-28", "amount": 10, "usd": None}, {"date": "2026-12-21", "amount": 70},
                    {"date": "2026-12-01", "amount": 5}, {"date": "2026-11-30", "amount": 1000}])
    p = run(st, date(2026, 12, 22), 7, True)
    assert p["spend"]["amount"] == 10
    assert p["prev"]["spend"]["amount"] == 70
    assert p["monthSpend"] == 85
    assert p["spendPerDay"] == 10


def test_pace_compares_same_time_of_day_and_ignores_one_spike():
    leads = [lead(f"t{i}", ms(2026, 12, 28, 9)) for i in range(3)]
    for d in range(1, 8):
        at = NOW - timedelta(days=d)
        leads += [lead(f"{d}-{i}", int(at.timestamp() * 1000) - 1000) for i in range(300 if d == 2 else 12)]
        leads += [lead(f"late{d}-{i}", int(at.timestamp() * 1000) + 1000) for i in range(20)]
    assert run(state(leads))["pace"] == {"today": 3, "usual": 12}


def test_truncated_lead_list():
    leads = [lead(i, ms(2026, 12, 26) + i) for i in range(crm.LEADS_LIMIT)]
    p = run(state(leads), date(2026, 12, 21), 7, True)
    assert p["truncated"] and p["prev"] is None and p["pace"] is None


class FakeCRM:
    """Sessiyasi eskirgan CRM: faqat login bergan cookie'ni qabul qiladi."""
    def __init__(self, broken=()):
        self.logins, self.broken = 0, broken

    def __call__(self, req):
        path = req.url.path
        if path == "/api/login":
            self.logins += 1
            return httpx.Response(200, json={}, headers={"set-cookie": "sid=new; Path=/; HttpOnly; Secure"})
        if req.headers.get("cookie") != "sid=new":
            return httpx.Response(401, json={})
        if path == "/api/me":
            return httpx.Response(200, json={"projects": [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]})
        if path in self.broken:
            return httpx.Response(500)
        return httpx.Response(200, json=state([]))


def use(monkeypatch, handler):
    real = httpx.AsyncClient
    monkeypatch.setattr(crm.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


def test_expired_saved_session_logs_in_again(monkeypatch):
    crm.COOKIE_FILE.write_text(json.dumps({"sid": "old"}))
    fake = FakeCRM()
    use(monkeypatch, fake)

    async def both():
        return await asyncio.gather(crm.get_stats(date(2026, 12, 28)), crm.get_stats(date(2026, 12, 28)))

    for r in asyncio.run(both()):
        assert len(r["projects"]) == 2
    assert fake.logins == 1
    assert json.loads(crm.COOKIE_FILE.read_text()) == {"sid": "new"}


def test_one_broken_project_does_not_hide_others(monkeypatch):
    use(monkeypatch, FakeCRM(broken=["/api/p/2/state"]))
    r = asyncio.run(crm.get_stats(date(2026, 12, 28)))
    assert [p["id"] for p in r["projects"]] == [1]
    assert r["failed"][0]["name"] == "B"


def test_all_broken_is_an_error(monkeypatch):
    use(monkeypatch, FakeCRM(broken=["/api/p/1/state", "/api/p/2/state"]))
    with pytest.raises(RuntimeError):
        asyncio.run(crm.get_stats(date(2026, 12, 28)))
