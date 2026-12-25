# تشغيل «اومجيا دراجون» الذكي (Gemini أو ChatGPT) على واتساب

المشروع **مفتوح (`Public`) وجاهز للنشر فوراً**:
`https://github.com/dorooscreator-hash/omegia-dragon`

## المتغيرات اللي تحطها في الاستضافة (Railway / Render):
حط **واحد من الاتنين** (أو الاتنين مع بعض للاحتياط!) واومجيا هيشتغل ذكي جداً أوتوماتيك مع بحث مباشر على النت وذاكرة محادثة:

```env
# اختيار 1 (الأقوى للبحث المجاني على جوجل):
GEMINI_API_KEY=مفتاحك_من_aistudio.google.com

# اختيار 2 (شات جي بي تي / OpenAI):
OPENAI_API_KEY=مفتاحك_من_platform.openai.com

# ربط واتساب (من developers.facebook.com):
WHATSAPP_ACCESS_TOKEN=التوكن_من_Meta
WHATSAPP_PHONE_NUMBER_ID=رقم_الهاتف_من_Meta
WHATSAPP_VERIFY_TOKEN=omegia2027
```

## رابط Webhook جوه Meta:
```
https://رابطك/webhooks/whatsapp
```
وكلمة السر: `omegia2027` ← وفعّل **`messages`**.

> ⚠️ متكتبش أي مفتاح أو توكن جوه ملفات GitHub لأن الرابط مفتوح (Public) — حطهم دايماً في خانة **Variables / Environment** جوه موقع الاستضافة فقط.
