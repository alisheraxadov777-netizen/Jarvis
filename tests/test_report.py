import asyncio
from datetime import date

from conftest import project, stats
from report import build_report, build_weekly, recommendations, split_message
from sources import demo


def test_daily_has_leads_spend_and_conversion():
    text = build_report(stats(project(total=20, spend=1_000_000, won=3, monthSpend=1_000_000, spendPerDay=500_000)),
                        budgets={"1": 5_000_000})
    assert "Yangi lidlar: <b>20</b>" in text
    assert "1 000 000 so'm" in text and "50 000 so'm" in text
    assert "15.0%" in text
    assert "(20%)" in text and "8 kunga" in text


def test_everything_from_crm_is_escaped():
    p = project(name="<A&B>", metaErrors=[{"name": None, "last_error": "<bad>"}])
    p["leads"]["bySource"] = {"<src>": 3}
    p["leads"]["byCampaign"] = {"<camp>": {"leads": 5, "won": 1, "lost": 0}}
    for text in (build_report(stats(p, failed=[{"name": "<f>", "error": "<e>"}])), build_weekly(stats(p))):
        for raw in ("<A", "<src", "<camp", "<bad", "<f>", "<e>"):
            assert raw not in text


def test_weekly_compares_with_previous_week():
    p = project(total=10, spend=1_000_000, prev=project(total=20, spend=1_000_000))
    text = build_weekly(stats(p, day="2026-12-21"))
    assert "21.12 – 27.12.2026" in text
    assert "▼50%" in text and "▲100%" in text
    assert "Lidlar o'tgan haftadan 50% kam" in text and "Lid narxi 100% oshdi" in text


def test_campaign_recommendations():
    p = project(total=30)
    p["leads"]["byCampaign"] = {"yomon": {"leads": 10, "won": 0, "lost": 8}, "yaxshi": {"leads": 10, "won": 3, "lost": 1},
                                "kichik": {"leads": 2, "won": 2, "lost": 0}}
    tips = "\n".join(recommendations(p))
    assert "«yomon»" in tips and "Eng yaxshi kampaniya «yaxshi»" in tips and "kichik" not in tips


def test_little_data_gives_no_advice():
    assert recommendations(project(total=3, spend=100_000, prev=project(total=5, spend=100_000))) == []


def test_split_keeps_every_line_under_limit():
    text = "\n".join(f"<b>qator {i}</b>" for i in range(600))
    parts = split_message(text)
    assert len(parts) > 1 and all(len(p) <= 4096 for p in parts)
    assert "\n".join(parts) == text


def test_demo_source_works_with_every_report():
    assert "Demo loyiha A" in build_report(asyncio.run(demo.get_stats(date(2026, 12, 28))))
    assert "Demo loyiha B" in build_weekly(asyncio.run(demo.get_stats(date(2026, 12, 21), 7, True)))
