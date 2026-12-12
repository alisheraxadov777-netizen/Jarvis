# Jarvis — targetolog uchun Telegram bot

Oqim CRM'ni (Cloudflare Worker) kuzatadi va Telegram'ga yuboradi:
- **Har kuni ertalab** kechagi hisobot: yangi lidlar (manbalar bo'yicha), reklama xarajati, lid narxi,
  bog'lanish tezligi, qo'ng'iroqlar (operatorlar bo'yicha), sotuvlar va otkazlar, kampaniyalar.
- **Har 15 daqiqada** tekshiruv, yangi muammo bo'lsa darhol xabar: 30 daqiqadan beri hech kim
  bog'lanmagan lidlar, o'tib ketgan qayta aloqalar, Facebook sahifa ulanish xatolari, pul ketib lid kelmasligi.
- `/bugun`, `/kecha` buyruqlari.

`CRM_URL` bo'sh bo'lsa demo ma'lumot bilan ishlaydi.

## 1. CRM tomonida (bir marta)
1. Cloudflare → Workers & Pages → `oqim-crm` → **Settings → Variables and Secrets → Add**:
   nomi `JARVIS_KEY`, turi **Secret**, qiymati — o'zingiz o'ylab topgan 30+ belgili tasodifiy matn.
2. **Edit code** → Jarvis manzili qo'shilgan yangi `oqim-worker.js` ni to'liq joylang → **Deploy**.
   (Manzil: `GET /api/jarvis/stats?date=YYYY-MM-DD`, `Authorization: Bearer <JARVIS_KEY>`; faqat o'qiydi.)

## 2. Botni ishga tushirish
1. Python 3.11+ o'rnating.
2. `pip install -r requirements.txt`
3. `.env.example` dan nusxa olib `.env` deb nomlang: `TELEGRAM_BOT_TOKEN`, `CRM_JARVIS_KEY` (CRM'dagi `JARVIS_KEY` bilan bir xil).
4. `python bot.py` → botga `/start` yozing → chat ID ni `.env` dagi `OWNER_CHAT_ID` ga yozing → botni qayta ishga tushiring.
5. `/bugun` bilan sinab ko'ring.
