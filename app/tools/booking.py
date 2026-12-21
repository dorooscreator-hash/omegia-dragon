"""Booking/reservation request drafter (always gated by founder approval)."""

from __future__ import annotations

from typing import Any

from app.database import create_approval_row, log_audit


def queue_booking_approval(
    session_id: str,
    channel: str,
    request_text: str,
    service: str = "حجز عام",
    when: str = "يُحدد عند التأكيد",
    people: int = 1,
) -> dict[str, Any]:
    """Queue a booking draft so the user confirms before any external commitment or payment."""
    approval = create_approval_row(
        session_id=session_id,
        channel=channel,
        action_type="booking_request",
        title=f"تجهيز {service}",
        summary=f"الطلب: {request_text}\nالميعاد: {when}\nعدد الأفراد: {people}",
        payload={
            "service": service,
            "when": when,
            "people": people,
            "request_text": request_text,
        },
    )
    log_audit(channel, "agent", "queue_booking", f"Pending booking approval {approval['id']}")
    return approval


async def execute_booking_request(payload: dict[str, Any]) -> str:
    """Confirm a drafted booking locally (ready to plug into official APIs later)."""
    service = payload.get("service", "الحجز")
    when = payload.get("when", "")
    return (
        f"تم اعتماد طلب ({service}) بنجاح! "
        f"تفاصيلك محفوظة وجاهزة ({when}). "
        "لما تربط خدمة الحجز الرسمية أو الدفع، الخطوة دي هتأكد الحجز مباشرة."
    )
