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
    Admin POST /admin/newsletter – add one or more emails to the newsletter list (IAM auth).
    Body: { "email": "one@example.com" }  or  { "emails": ["a@x.com", "b@x.com"] }
    """
    try:
        body = event.get("body") or "{}"
        if isinstance(body, str):
            data = json.loads(body)
        else:
            data = body
    except json.JSONDecodeError:
        return _response(400, {"error": "Invalid JSON body"})

    emails: List[str] = []
    if "emails" in data and isinstance(data["emails"], list):
        emails = [str(e).strip().lower() for e in data["emails"] if e]
    elif data.get("email"):
        emails = [(data.get("email") or "").strip().lower()]
        if not emails[0]:
            emails = []

    if not emails:
        return _response(400, {"error": "email or emails array is required"})

    added = []
    for email in emails:
        if not email:
            continue
        try:
            newsletter_service.add_subscriber(email, source="admin")
            added.append(email)
            try:
                email_service.send_newsletter_subscription_confirmation(email)
            except Exception as exc:
                logger.exception("Failed to send subscription confirmation to %s: %s", email, exc)
        except Exception as exc:
            logger.exception("Failed to add subscriber %s: %s", email, exc)

    return _response(
        200,
        {"message": "Newsletter list updated", "added": added, "count": len(added)},
    )
