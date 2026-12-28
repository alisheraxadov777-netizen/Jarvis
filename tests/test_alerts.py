from datetime import datetime

import alerts
from conftest import project, stats

NOON = datetime(2026, 12, 28, 13, 0)


def check(p, state, now=NOON):
    return alerts.check(stats(p), state, now)


def test_new_untouched_lead_is_reported_even_if_count_is_same():
    msgs, st = check(project(untouchedIds=["a"]), {})
    assert msgs == []  # birinchi tekshiruv faqat eslab qoladi
    msgs, st = check(project(untouchedIds=["b"]), st)
    assert len(msgs) == 1 and "yana 1 ta" in msgs[0]
    assert check(project(untouchedIds=["b"]), st)[0] == []


def test_unreadable_project_keeps_its_state():
    _, st = check(project(untouchedIds=["a"]), {})
    _, st = alerts.check(stats(), st, NOON)
    assert check(project(untouchedIds=["a"]), st)[0] == []


def test_lead_drop_once_a_day():
    p = project(total=4, pace={"today": 4, "usual": 12})
    msgs, st = check(p, {})
    assert "keskin kamaydi" in msgs[0]
    assert check(p, st)[0] == []
    assert check(p, st, datetime(2026, 12, 29, 13))[0]


def test_lead_drop_ignores_noise():
    assert not alerts.lead_drop({"today": 2, "usual": 6}, 50)
    assert not alerts.lead_drop({"today": 7, "usual": 12}, 50)
    assert not alerts.lead_drop(None, 50)
    assert alerts.lead_drop({"today": 0, "usual": 5}, 50)


def test_spend_without_leads_only_after_noon():
    p = project(total=0, spend=100000)
    assert check(p, {}, datetime(2026, 12, 28, 9))[0] == []
    assert "lid yo'q" in check(p, {})[0][0]


def test_budget_levels_fire_once_each_and_reset_next_month():
    st = alerts.set_budget({}, "1", 1_000_000)
    assert check(project(monthSpend=790_000), st)[0] == []
    msgs, st = check(project(monthSpend=850_000, spendPerDay=50_000), st)
    assert "85%" in msgs[0] and "3 kunga" in msgs[0]
    assert check(project(monthSpend=900_000), st)[0] == []
    msgs, st = check(project(monthSpend=1_200_000), st)
    assert "tugadi" in msgs[0] and "200 000" in msgs[0]
    assert check(project(monthSpend=1_300_000), st)[0] == []
    assert check(project(monthSpend=850_000), st, datetime(2027, 1, 20, 13))[0]


def test_changing_budget_rearms_alert():
    st = alerts.set_budget({}, "1", 1_000_000)
    _, st = check(project(monthSpend=850_000), st)
    st = alerts.set_budget(st, "1", 1_010_000)
    assert check(project(monthSpend=850_000), st)[0]
    assert alerts.set_budget(st, "1", 0)["budgets"] == {}
