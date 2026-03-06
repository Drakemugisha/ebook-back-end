import json
import logging
from typing import Any, Dict

from services import email_service


logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Generic SES email sender Lambda.
    Expects event/body with:
      {
        "type": "preorder_confirmation" | "purchase_confirmation" | "download_link" | "preorder_release",
        "email": "...",
        "ebook_id": "...",
        "download_url": "..."  # when needed
      }
    """
    body = event.get("body") or event
    if isinstance(body, str):
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return _response(400, {"error": "Invalid JSON body"})
    else:
        payload = body

    email = (payload.get("email") or "").strip().lower()
    ebook_id = (payload.get("ebook_id") or "").strip()
    email_type = (payload.get("type") or "").strip()
    download_url = payload.get("download_url")

    if not email or not ebook_id or not email_type:
        return _response(400, {"error": "email, ebook_id and type are required"})

    try:
        if email_type == "preorder_confirmation":
            resp = email_service.send_preorder_confirmation(email, ebook_id)
        elif email_type == "purchase_confirmation":
            resp = email_service.send_purchase_confirmation(email, ebook_id)
        elif email_type == "download_link":
            if not download_url:
                return _response(400, {"error": "download_url is required for download_link type"})
            resp = email_service.send_download_link(email, ebook_id, download_url)
        elif email_type == "preorder_release":
            if not download_url:
                return _response(400, {"error": "download_url is required for preorder_release type"})
            resp = email_service.send_preorder_release_notification(email, ebook_id, download_url)
        else:
            return _response(400, {"error": "Unknown email type"})

        return _response(200, {"message": "Email sent", "ses_message_id": resp.get("MessageId")})
    except Exception as exc:
        logger.exception("Failed to send email: %s", exc)
        return _response(500, {"error": "Internal server error"})

