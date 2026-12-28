import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# load_dotenv mavjud qiymatlarni almashtirmaydi: testlar haqiqiy .env ga bog'liq emas
os.environ.update(TELEGRAM_BOT_TOKEN="1:test", OWNER_CHAT_ID="42", CRM_URL="https://crm.test", CRM_EMAIL="j@x.uz",
                  CRM_PASSWORD="p", TIMEZONE="Asia/Tashkent", REPORT_TIME="09:00", CHECK_MINUTES="15",
                  BUDGET_WARN_PERCENT="80", LEAD_DROP_PERCENT="50")


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    import storage
    from sources import crm
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(crm, "COOKIE_FILE", tmp_path / ".crm_session")
    monkeypatch.setattr(crm, "_client", None)


def project(pid=1, name="Umra", total=10, spend=0, **over):
    p = {"id": pid, "name": name,
         "leads": {"total": total, "bySource": {"meta": total}, "byCampaign": {}, "contacted": total,
                   "avgFirstContactMin": 5},
         "won": 1, "lost": 2, "dealSum": 0, "calls": {"total": 0, "byResult": {}, "byUser": {}},
         "spend": {"amount": spend, "usd": 0}, "truncated": False, "untouchedIds": [], "overdueIds": [],
         "metaErrors": [], "monthSpend": 0, "spendPerDay": 0, "pace": None}
    return {**p, **over}


def stats(*projects, day="2026-12-28", failed=()):
    return {"date": day, "projects": list(projects), "failed": list(failed)}
