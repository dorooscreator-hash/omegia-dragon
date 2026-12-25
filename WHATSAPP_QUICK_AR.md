# تشغيل اومجيا دراجون الذكي على واتساب (في 3 دقايق)

المشروع دلوقتي اتطوّر بحيث **أول ما تحط `GEMINI_API_KEY` بس**، يشتغل لوحده بذكاء عالي مع:
- **بحث مباشر على النت (Google Search)** للأخبار والأسعار وأي سؤال حديث.
- **ذاكرة محادثة** عشان يفتكر الكلام اللي قبل كده على واتساب.
- **ردود كاملة** متقسمة أوتوماتيك لو طويلة.

## المتغيرات اللي تحطها في الاستضافة (Railway / Render):
```env
GEMINI_API_KEY=مفتاحك_المجاني_من_aistudio.google.com
WHATSAPP_ACCESS_TOKEN=التوكن_من_developers.facebook.com
WHATSAPP_PHONE_NUMBER_ID=رقم_الهاتف_من_Meta
WHATSAPP_VERIFY_TOKEN=omegia2027
```

## رابط Webhook جوه Meta:
```
https://رابطك/webhooks/whatsapp
```
وكلمة السر: `omegia2027` ← وفعّل **`messages`**.
