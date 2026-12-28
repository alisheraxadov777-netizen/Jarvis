"""Bot xotirasi: byudjetlar, yuborilgan hisobotlar va alertlar. Qayta ishga tushganda ham saqlanib qoladi."""
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("jarvis")

DATA_DIR = Path(os.getenv("DATA_DIR") or Path(__file__).resolve().parent / "data")
STATE_FILE = DATA_DIR / "state.json"


def load() -> dict:
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(state, dict):
            return state
        raise ValueError("kutilmagan format")
    except FileNotFoundError:
        return {}
    except ValueError as e:
        # Buzilgan faylni o'chirmaymiz: ichidagi byudjetlarni qo'lda tiklash mumkin bo'lsin.
        backup = STATE_FILE.with_suffix(".broken.json")
        STATE_FILE.replace(backup)
        log.error("state.json buzilgan (%s), %s ga ko'chirildi", e, backup.name)
        return {}


def save(state: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_FILE)
