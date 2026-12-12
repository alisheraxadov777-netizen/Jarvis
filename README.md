# Jarvis — targetolog uchun Telegram bot

Har kuni kechagi reklama natijalarini (sarf, lidlar, CPL, CTR, sotuvlar) Telegram'ga yuboradi
va lid narxi qimmatlashsa yoki pul sarflanib lid kelmasa ogohlantiradi.
Hozir **demo ma'lumot** bilan ishlaydi; keyingi qadamda Meta Ads / CRM ga ulanadi.

## Ishga tushirish (kompyuterda)
1. Python 3.11+ o'rnating.
2. `pip install -r requirements.txt`
3. `.env.example` dan nusxa olib `.env` deb nomlang, `TELEGRAM_BOT_TOKEN` ni yozing.
4. `python bot.py` → botga `/start` yozing → chat ID ni `.env` dagi `OWNER_CHAT_ID` ga yozing → botni qayta ishga tushiring.
5. `/kecha` yoki `/bugun` bilan sinab ko'ring.
