"""Pydantic API schemas shared across Web, Telegram, WhatsApp, and future 2029 Mobile App."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str = Field(default="web-default", min_length=1, max_length=120)
    channel: str = Field(default="web", max_length=40)
    user_id: str = Field(default="founder", max_length=120)


class ChatResponse(BaseModel):
    session_id: str
    channel: str
    reply: str
    tool_used: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    provider: str
    model: str


class ReminderCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)
    due_at: str = Field(..., description="ISO-8601 timestamp or YYYY-MM-DD HH:MM")
    note: str = Field(default="", max_length=1000)
    channel: str = Field(default="web")
    session_id: str = Field(default="web-default")


class ProjectBuildRequest(BaseModel):
    prompt: str = Field(..., min_length=2, max_length=2000)
    title: str | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    note: str = Field(default="", max_length=500)


class ModelSwitchHint(BaseModel):
    provider: str
    model: str
