# Jarvis — targetolog uchun Telegram bot

Oqim CRM'ni (Cloudflare Worker) kuzatadi va Telegram'ga yuboradi:
- **Har kuni ertalab** kechagi hisobot: yangi lidlar (manbalar bo'yicha), reklama xarajati, lid narxi,
  bog'lanish tezligi, qo'ng'iroqlar (operatorlar bo'yicha), sotuvlar va otkazlar, kampaniyalar.
- **Har 15 daqiqada** tekshiruv, faqat yangi muammo chiqsa darhol xabar: 30 daqiqadan beri hech kim
  bog'lanmagan lidlar, o'tib ketgan qayta aloqalar, Facebook sahifa ulanish xatolari, pul ketib lid kelmasligi.
- `/bugun`, `/kecha` buyruqlari.

`CRM_URL` bo'sh bo'lsa demo ma'lumot bilan ishlaydi.

## 1. CRM tomonida (bir marta, kodga tegilmaydi)
CRM'da **Jamoa → + Xodim qo'shish**: ismi `Jarvis`, alohida pochta (masalan `jarvis@...`), kuchli parol, rol **admin**.
Hisobot kerak bo'lgan har bir loyihaga shu akkauntni qo'shing. Bot shu akkaunt bilan o'zi kiradi va faqat o'qiydi.

## 2. Botni ishga tushirish
1. Python 3.11+ o'rnating.
2. `pip install -r requirements.txt`
3. `.env.example` dan nusxa olib `.env` deb nomlang: `TELEGRAM_BOT_TOKEN`, `CRM_EMAIL`, `CRM_PASSWORD` (Jarvis akkaunti).
4. `python bot.py` → botga `/start` yozing → chat ID ni `.env` dagi `OWNER_CHAT_ID` ga yozing → botni qayta ishga tushiring.
5. `/bugun` bilan sinab ko'ring.
