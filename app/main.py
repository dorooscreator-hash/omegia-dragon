"""Omegia Dragon Core API v1 (Web Console + Telegram + WhatsApp + Future 2029 Mobile App)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.brain.agent import run_agent
from app.channels.telegram_bot import handle_telegram_update
from app.channels.whatsapp import handle_whatsapp_webhook, verify_whatsapp_webhook
from app.config import get_settings
from app.database import (
    clear_messages,
    delete_reminder_row,
    get_approval_row,
    get_stats,
    init_db,
    list_approvals,
    list_audit_logs,
    list_messages,
    list_projects,
    list_reminders,
    log_audit,
    mark_reminder_status,
    update_approval_decision,
)
from app.models import (
    ApprovalDecisionRequest,
    ChatRequest,
    ChatResponse,
    ProjectBuildRequest,
    ReminderCreateRequest,
)
from app.tools.booking import execute_booking_request
from app.tools.builder import build_website, read_project_file
from app.tools.messaging import execute_send_message
from app.tools.reminders import dispatch_due_reminders, schedule_reminder

STATIC_DIR = Path(__file__).resolve().parent / "static"

ROADMAP_DATA = [
    {
        "year": "2027",
        "phase": "المرحلة الأولى — التأسيس",
        "status": "current",
        "summary": "نبني المخ الأساسي (Omegia Core)، صفحة التحكم، ربط تليجرام وواتساب، وأول نسخة من الموديل الخاص.",
        "milestones": [
            "تشغيل المخ الموحد والأدوات الأساسية",
            "تجهيز ربط تليجرام وواتساب",
            "بناء المواقع والتذكيرات ونظام الموافقات",
            "تجميع بيانات عربية عشان تدريب الموديل",
        ],
    },
    {
        "year": "2028",
        "phase": "المرحلة الثانية — النسخة التجريبية",
        "status": "planned",
        "summary": "إطلاق النسخة التجريبية العامة (Beta) على واتساب وتليجرام للناس تجربة حقيقية.",
        "milestones": [
            "فتح حسابات للمستخدمين على واتساب وتليجرام",
            "تحسين موديل omegia-dragon بتدريب LoRA",
            "متابعة السرعة والجودة وقياس رضا الناس",
            "إضافة خدمات حجز وإرسال رسمية",
        ],
    },
    {
        "year": "2029",
        "phase": "المرحلة الثالثة — تطبيق الموبايل",
        "status": "planned",
        "summary": "تطوير تطبيق أندرويد وآيفون مربوط بنفس المخ الأساسي من غير ما نعيد الشغل من الأول.",
        "milestones": [
            "بناء تطبيق الموبايل (Flutter أو React Native)",
            "إشعارات فورية للتذكيرات والموافقات",
            "دعم الصوت والكتابة بالعربي بسهولة",
            "ربط التطبيق بحسابك على واتساب وتليجرام",
        ],
    },
    {
        "year": "2030",
        "phase": "المرحلة الرابعة — التوسع والاستثمار",
        "status": "vision",
        "summary": "إن شاء الله توسع كبير لشركة OMEGIA نحو هدف مليار جنيه استثمار في التكنولوجيا.",
        "milestones": [
            "منظومة وكلاء متعددة لخدمة الشركات والأفراد",
            "بنية سحابية قوية وموديلات متخصصة",
            "شراكات تقنية واستثمارية كبرى",
            "انتشار في مصر والوطن العربي",
        ],
    },
]

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    if not scheduler.running:
        scheduler.add_job(dispatch_due_reminders, "interval", seconds=30, id="reminder_check", replace_existing=True)
        scheduler.start()
    try:
        yield
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=False)


app = FastAPI(
    title="Omegia Dragon Core API",
    description="المخ الموحد لشركة OMEGIA — يخدم الويب، تليجرام، واتساب، وتطبيق 2029",
    version=__version__,
    lifespan=lifespan,
)

# Static assets and sandbox preview mounts
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
get_settings().ensure_dirs()
app.mount(
    "/sandbox",
    StaticFiles(directory=str(get_settings().sandbox_dir), html=True),
    name="sandbox",
)


@app.get("/", include_in_schema=False)
async def serve_console() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
async def serve_favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "assets" / "omegia-logo.jpg", media_type="image/jpeg")


@app.get("/api/v1/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    effective_provider = settings.model_provider
    if effective_provider == "demo":
        if settings.gemini_api_key:
            effective_provider = "gemini"
        elif settings.openai_api_key:
            effective_provider = "openai"
    return {
        "status": "ok",
        "app": settings.app_name,
        "brand_ar": settings.brand_ar,
        "slogan_ar": settings.slogan_ar,
        "version": __version__,
        "model_provider": effective_provider,
        "model_name": settings.model_name,
        "stats": get_stats(),
        "channels": {
            "web": {"configured": True, "label": "صفحة التحكم"},
            "telegram": {
                "configured": bool(settings.telegram_bot_token),
                "label": "تليجرام",
            },
            "whatsapp": {
                "configured": bool(
                    settings.whatsapp_access_token and settings.whatsapp_phone_number_id
                ),
                "label": "واتساب",
            },
            "email": {
                "configured": bool(settings.smtp_host and settings.smtp_username),
                "label": "الإيميل",
            },
            "mobile_2029": {"configured": False, "label": "تطبيق الموبايل (2029)"},
        },
        "require_approval": settings.require_approval,
    }


@app.get("/api/v1/roadmap")
async def get_roadmap() -> dict[str, Any]:
    return {"items": ROADMAP_DATA}


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    res = await run_agent(
        user_message=req.message,
        session_id=req.session_id,
        channel=req.channel,
        user_id=req.user_id,
    )
    return ChatResponse(**res)


@app.get("/api/v1/messages")
async def get_messages(session_id: str = Query(default="web-default"), limit: int = 50) -> dict[str, Any]:
    return {"session_id": session_id, "messages": list_messages(session_id, limit=limit)}


@app.delete("/api/v1/messages")
async def reset_messages(session_id: str = Query(default="web-default")) -> dict[str, Any]:
    clear_messages(session_id)
    log_audit("web", "founder", "clear_chat", session_id)
    return {"ok": True}


# --- Reminders ---
@app.get("/api/v1/reminders")
async def get_reminders(status: str | None = None) -> dict[str, Any]:
    return {"reminders": list_reminders(status=status)}


@app.post("/api/v1/reminders")
async def create_reminder(req: ReminderCreateRequest) -> dict[str, Any]:
    row = schedule_reminder(
        session_id=req.session_id,
        channel=req.channel,
        title=req.title,
        due_at=req.due_at,
        note=req.note,
    )
    return {"reminder": row}


@app.post("/api/v1/reminders/{reminder_id}/done")
async def complete_reminder(reminder_id: str) -> dict[str, Any]:
    row = mark_reminder_status(reminder_id, "done")
    if not row:
        raise HTTPException(status_code=404, detail="التذكير غير موجود")
    return {"reminder": row}


@app.delete("/api/v1/reminders/{reminder_id}")
async def remove_reminder(reminder_id: str) -> dict[str, Any]:
    if not delete_reminder_row(reminder_id):
        raise HTTPException(status_code=404, detail="التذكير غير موجود")
    return {"ok": True}


# --- Approvals ---
@app.get("/api/v1/approvals")
async def get_approvals(status: str | None = None) -> dict[str, Any]:
    return {"approvals": list_approvals(status=status)}


@app.post("/api/v1/approvals/{approval_id}/decide")
async def decide_approval(approval_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
    item = get_approval_row(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="الطلب غير موجود")
    if item["status"] != "pending":
        raise HTTPException(status_code=409, detail="تم اتخاذ قرار في الطلب ده قبل كده")

    if req.decision == "reject":
        result_text = f"تم رفض الطلب وإيقافه بأمان.{(' ملاحظة: ' + req.note) if req.note else ''}"
        updated = update_approval_decision(approval_id, "rejected", result_text)
        log_audit("web", "founder", "approval_rejected", approval_id)
        return {"approval": updated}

    # Execute approved action safely
    action_type = item["action_type"]
    payload = item["payload"]
    if action_type == "send_message":
        result_text = await execute_send_message(payload)
    elif action_type == "booking_request":
        result_text = await execute_booking_request(payload)
    else:
        result_text = "تمت الموافقة وتسجيل العملية."

    updated = update_approval_decision(approval_id, "approved", result_text)
    log_audit("web", "founder", "approval_approved", f"{approval_id}: {result_text[:120]}")
    return {"approval": updated}


# --- Sandbox Projects (Website Builder) ---
@app.get("/api/v1/projects")
async def get_projects() -> dict[str, Any]:
    return {"projects": list_projects()}


@app.post("/api/v1/projects/build")
async def create_project(req: ProjectBuildRequest) -> dict[str, Any]:
    project = build_website(prompt=req.prompt, title=req.title, channel="web", actor="founder")
    return {"project": project}


@app.get("/api/v1/projects/{slug}/files/{filename}")
async def get_project_file(slug: str, filename: str) -> dict[str, Any]:
    try:
        content = read_project_file(slug, filename)
    except ValueError:
        raise HTTPException(status_code=400, detail="مسار غير مسموح")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    return {"slug": slug, "filename": filename, "content": content}


# --- Audit Log ---
@app.get("/api/v1/audit")
async def get_audit(limit: int = 30) -> dict[str, Any]:
    return {"logs": list_audit_logs(limit=limit)}


# --- Telegram Webhook ---
@app.post("/webhooks/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> JSONResponse:
    settings = get_settings()
    if settings.telegram_bot_token and x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid Telegram webhook secret")
    update = await request.json()
    result = await handle_telegram_update(update)
    return JSONResponse(result)


# --- WhatsApp Cloud API Webhook ---
@app.get("/webhooks/whatsapp")
async def whatsapp_verify(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    challenge = verify_whatsapp_webhook(hub_mode, hub_verify_token, hub_challenge)
    if challenge is None:
        raise HTTPException(status_code=403, detail="WhatsApp verification failed")
    return PlainTextResponse(challenge)


@app.post("/webhooks/whatsapp")
async def whatsapp_incoming(request: Request) -> JSONResponse:
    payload = await request.json()
    result = await handle_whatsapp_webhook(payload)
    return JSONResponse(result)
