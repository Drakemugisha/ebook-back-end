import json
import logging
from typing import Any, Dict, List

from services import newsletter_service
from services import email_service


logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Admin POST /admin/newsletter/broadcast – send an email to all newsletter subscribers (IAM auth).
    Body: { "subject": "Newsletter title", "body": "Plain text content" }
    Optional: "body_html" for HTML version.
    """
    try:
        body = event.get("body") or "{}"
        if isinstance(body, str):
            data = json.loads(body)
        else:
            data = body
    except json.JSONDecodeError:
        return _response(400, {"error": "Invalid JSON body"})

    subject = (data.get("subject") or "").strip()
    body_text = (data.get("body") or data.get("body_text") or "").strip()
    body_html = (data.get("body_html") or "").strip() or None

    if not subject or not body_text:
        return _response(400, {"error": "subject and body (or body_text) are required"})

    try:
        subscribers: List[dict] = newsletter_service.list_all_subscribers()
        emails = [s.get("email") for s in subscribers if s.get("email")]
    except Exception as exc:
        logger.exception("Failed to list subscribers: %s", exc)
        return _response(500, {"error": "Failed to load subscribers"})

    if not emails:
        return _response(200, {"message": "No subscribers to email", "sent_count": 0, "failed": []})

    sent: List[str] = []
    failed: List[str] = []
    for email in emails:
        try:
            email_service.send_newsletter_broadcast(
                recipient=email,
                subject=subject,
                body_text=body_text,
                body_html=body_html,
            )
            sent.append(email)
        except Exception as exc:
            logger.exception("Failed to send broadcast to %s: %s", email, exc)
            failed.append(email)

    return _response(
        200,
        {
            "message": "Broadcast completed",
            "sent_count": len(sent),
            "failed_count": len(failed),
            "sent": sent,
            "failed": failed,
        },
    )
