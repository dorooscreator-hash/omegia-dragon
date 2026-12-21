# OMEGIA — اومجيا دراجون (النسخة الأولى v0.1)

> **اومجيا .. نحو مستقبل أذكى**

ده المشروع الأساسي لوكيل **اومجيا دراجون**، معمول بمعمارية **مخ واحد .. قنوات كتيرة**:
- **صفحة تحكم عربية (الويب)** بشعار وألوان اومجيا.
- **تليجرام** (Webhook جاهز + تشغيل سهل من جهازك بـ `run_telegram_polling.py`).
- **واتساب** (Webhook رسمي لـ WhatsApp Cloud API من Meta).
- **تطبيق الموبايل (2029)** — هيتوصل مباشرة بنفس الـ API (`/api/v1/*`).

---

## التشغيل السريع (في 3 خطوات)

```bash
cd /home/antigravity/omegia-dragon
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

وبعدها افتح في المتصفح:
`http://localhost:8000`

بيشتغل فوراً على **الوضع التجريبي (`demo`)** من غير ما تحتاج تحط أي مفتاح API!

---

## إزاي تشغّل موديلك الخاص `omegia-dragon` على Ollama؟

1. ثبّت **Ollama** على جهازك.
2. نفّذ الأوامر دي:
   ```bash
   ollama pull qwen2.5-coder:7b
   ollama create omegia-dragon -f model/Modelfile
   ```
3. انسخ `.env.example` لملف `.env` وعدّل السطر:
   ```env
   OMEGIA_MODEL_PROVIDER="ollama"
   OMEGIA_MODEL_NAME="omegia-dragon"
   ```

---

## إزاي تربط تليجرام؟

1. كلم **@BotFather** على تليجرام واعمل بوت جديد وخد التوكن.
2. حط التوكن في ملف `.env`:
   ```env
   TELEGRAM_BOT_TOKEN="التوكن_بتاعك"
   ```
3. شغّل البوت من جهازك مباشرة:
   ```bash
   python run_telegram_polling.py
   ```
   (أو اربط رابط Webhook على `/webhooks/telegram` لما ترفع السيرفر على النت.)

---

## إزاي تربط واتساب؟

1. من حساب المطورين في Meta فعّل **WhatsApp Cloud API**.
2. حط القيم دي في `.env`:
   ```env
   WHATSAPP_ACCESS_TOKEN="..."
   WHATSAPP_PHONE_NUMBER_ID="..."
   WHATSAPP_VERIFY_TOKEN="كلمة_سر_تختارها"
   ```
3. حط رابط الـ Webhook عند Meta:
   `https://دومينك/webhooks/whatsapp`

---

## إزاي تدرب الموديل بتاعك (Fine-Tuning)؟

تلاقي سكريبت البداية جاهز في:
- `model/train_lora.py`
- `model/dataset_sample.jsonl`

(بيحتاج كارت شاشة GPU أو حساب Google Colab مجاني.)

---

## تشغيل الاختبارات

```bash
pytest -v
```
