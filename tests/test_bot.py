import asyncio
import logging
from datetime import datetime
from types import SimpleNamespace

import pytest

import bot
import storage
from conftest import project, stats


class Env:
    def __init__(self, monkeypatch):
        self.sent, self.calls, self.fail, self.projects = [], [], None, [project()]
        self.time = datetime(2026, 12, 29, 8, 59, tzinfo=bot.TZ)  # seshanba
        self.telegram_fail = False
        self.context = SimpleNamespace(bot=self, bot_data={}, args=[])
        monkeypatch.setattr(bot, "now", lambda: self.time)
        monkeypatch.setattr(bot, "source", self)

    async def send_message(self, chat, text, parse_mode):
        if self.telegram_fail:
            raise ConnectionError("telegram")
        self.sent.append(text)

    async def get_stats(self, day, days=1, with_prev=False):
        self.calls.append((day.isoformat(), days))
        if self.fail:
            raise self.fail
        return stats(*self.projects, day=day.isoformat())

    def at(self, *a):
        self.time = datetime(*a, tzinfo=bot.TZ)
        asyncio.run(bot.reports_job(self.context))


@pytest.fixture
def env(monkeypatch):
    return Env(monkeypatch)


def test_daily_is_sent_once_at_report_time(env):
    env.at(2026, 12, 29, 8, 59)
    assert env.sent == []
    env.at(2026, 12, 29, 9, 0)
    env.at(2026, 12, 29, 9, 1)
    assert env.calls == [("2026-12-28", 1)] and len(env.sent) == 1


def test_missed_daily_is_sent_after_restart(env):
    env.at(2026, 12, 29, 14, 30)
    assert len(env.sent) == 1


def test_weekly_on_monday_covers_last_full_week(env):
    env.at(2026, 12, 29, 9, 0)  # hafta o'rtasida yoqildi: xulosa yo'q
    env.at(2027, 1, 4, 8, 0)
    env.calls.clear()
    env.at(2027, 1, 4, 9, 0)
    env.at(2027, 1, 4, 9, 1)
    assert env.calls == [("2027-01-03", 1), ("2026-12-28", 7)]
    assert "Haftalik xulosa" in env.sent[-1]


def test_failed_report_is_retried_and_error_is_escaped(env):
    env.fail = RuntimeError("<html> xato")
    env.at(2026, 12, 29, 9, 0)
    env.at(2026, 12, 29, 9, 1)
    env.at(2026, 12, 29, 9, 11)
    assert len(env.sent) == 1 and "&lt;html&gt;" in env.sent[0]
    env.fail = None
    env.at(2026, 12, 29, 9, 22)
    assert "Kunlik hisobot" in env.sent[-1]


def test_alert_is_not_lost_when_telegram_fails(env):
    asyncio.run(bot.watch_job(env.context))
    env.projects = [project(untouchedIds=["a"])]
    env.telegram_fail = True
    with pytest.raises(ConnectionError):
        asyncio.run(bot.watch_job(env.context))
    env.telegram_fail = False
    asyncio.run(bot.watch_job(env.context))
    asyncio.run(bot.watch_job(env.context))
    assert len(env.sent) == 1 and "javobsiz" in env.sent[0]


def test_crm_outage_is_reported_once_with_recovery(env):
    env.fail = RuntimeError("yiqildi")
    for _ in range(5):
        asyncio.run(bot.watch_job(env.context))
    assert len(env.sent) == 1
    env.fail = None
    asyncio.run(bot.watch_job(env.context))
    assert "tiklandi" in env.sent[-1]


def test_budget_command(env):
    text = asyncio.run(bot.budget_text(["1", "5", "mln"]))
    assert "5 000 000" in text and storage.load()["budgets"] == {"1": 5_000_000}
    assert "Tushunmadim" in asyncio.run(bot.budget_text(["9", "5mln"]))
    assert "Tushunmadim" in asyncio.run(bot.budget_text(["1"]))
    asyncio.run(bot.budget_text(["1", "0"]))
    assert storage.load()["budgets"] == {}


@pytest.mark.parametrize("text,value", [("5000000", 5_000_000), ("5 000 000", 5_000_000), ("1,5 mln", 1_500_000),
                                        ("800ming", 800_000), ("0", 0), ("abc", None), ("-5", None), ("", None),
                                        ("1.500", None)])
def test_parse_amount(text, value):
    assert bot.parse_amount(text) == value


def test_strangers_get_nothing(env):
    update = SimpleNamespace(effective_chat=SimpleNamespace(id=7))
    for cmd in (bot.today_cmd, bot.yesterday_cmd, bot.week_cmd, bot.budget_cmd):
        asyncio.run(cmd(update, env.context))
    assert env.sent == [] and env.calls == []


def test_token_is_not_logged():
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)


def test_broken_state_file_is_kept_aside(tmp_path):
    storage.STATE_FILE.write_text("{oops")
    assert storage.load() == {}
    assert (tmp_path / "state.broken.json").read_text() == "{oops"
