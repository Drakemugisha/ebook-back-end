import json
import logging
from typing import Any, Dict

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
    Public POST /newsletter/subscribe – add email to newsletter list.
    Body: { "email": "user@example.com" }
    """
    try:
        body = event.get("body") or "{}"
        if isinstance(body, str):
            data = json.loads(body)
        else:
            data = body
    except json.JSONDecodeError:
        return _response(400, {"error": "Invalid JSON body"})

    email = (data.get("email") or "").strip().lower()
    if not email:
        return _response(400, {"error": "email is required"})

    try:
        newsletter_service.add_subscriber(email, source="signup")
        try:
            email_service.send_newsletter_subscription_confirmation(email)
        except Exception as exc:
            logger.exception("Failed to send subscription confirmation email: %s", exc)
        return _response(200, {"message": "Subscribed successfully", "email": email})
    except Exception as exc:
        logger.exception("Newsletter subscribe failed: %s", exc)
        return _response(500, {"error": "Internal server error"})
