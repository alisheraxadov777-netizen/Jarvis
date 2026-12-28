# Jarvis — targetolog uchun Telegram bot

Oqim CRM'ni (Cloudflare Worker) kuzatadi va Telegram'ga yuboradi:
- **Har kuni** `REPORT_TIME` da kechagi hisobot: yangi lidlar (manbalar bo'yicha), reklama xarajati, lid narxi,
  konversiya, bog'lanish tezligi, qo'ng'iroqlar, sotuvlar va otkazlar, kampaniyalar, byudjet holati.
- **Har dushanba** haftalik xulosa: oldingi haftaga nisbatan o'zgarish, kampaniyalar natijasi va tavsiyalar.
- **Har 15 daqiqada** tekshiruv, faqat yangi muammo chiqsa darhol xabar:
  - oylik reklama byudjetining 80% i sarflansa va byudjet tugasa;
  - lidlar keskin kamaysa (bugun shu vaqtgacha kelgani oldingi 7 kundagi odatdagidan 50% va undan ko'p past);
  - tushdan keyin ham pul ketib, lid kelmasa;
  - lidga 30 daqiqa hech kim bog'lanmasa, qayta aloqa vaqti o'tib ketsa, Facebook sahifa ulanishida xato chiqsa;
  - CRM ketma-ket 3 marta javob bermasa.
- `/bugun`, `/kecha`, `/hafta`, `/byudjet` buyruqlari.

Bot hisobot vaqtida o'chiq bo'lsa yoki CRM ishlamasa, hisobot yo'qolmaydi, keyinroq yuboriladi.

**Byudjet:** CRM'da byudjet yo'q, shuning uchun uni botga aytasiz: `/byudjet 1 5 mln` (1 — loyiha raqami).
Sarf CRM'dagi reklama xarajatidan olinadi, ya'ni CRM'ga xarajat kiritilmasa, byudjet alerti ham kelmaydi.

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

Bot holati (byudjetlar, yuborilgan alertlar) `data/` papkasida saqlanadi. Serverda uni doimiy diskka qo'ying:
`DATA_DIR=/app/data`.

## Testlar
`pip install pytest`, keyin `python -m pytest`
