import json
import logging
from typing import Any, Dict

from services import dynamodb_service
from services import flutterwave_service
from services import email_service
from services import newsletter_service
from utils import security
from services import s3_service


logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
        },
        "body": json.dumps(body),
    }


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Flutterwave webhook handler.
    Verifies webhook and marks payment as paid, creates download token,
    and sends purchase confirmation + download link email.
    """
    headers = event.get("headers") or {}

    body_raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        import base64

        body_bytes = base64.b64decode(body_raw)
    else:
        body_bytes = body_raw.encode("utf-8")

    if not flutterwave_service.verify_webhook(headers, body_bytes):
        return _response(401, {"error": "Invalid webhook signature"})

    try:
        body = json.loads(body_bytes.decode("utf-8"))
    except json.JSONDecodeError:
        logger.error("Invalid JSON in webhook body.")
        return _response(400, {"error": "Invalid JSON"})

    logger.info("Received Flutterwave webhook: %s", body)

    # Flutterwave payload example structure:
    # { "event": "charge.completed", "data": { "status": "successful", "tx_ref": "...", "customer": {...}, "id": ... } }
    data = body.get("data") or {}
    status = data.get("status")
    tx_ref = data.get("tx_ref")
    customer = data.get("customer") or {}
    email = (customer.get("email") or "").lower()
    meta = data.get("meta") or {}
    ebook_id = meta.get("ebook_id") or ""

    if status != "successful" or not email or not ebook_id:
        logger.warning("Ignoring webhook with non-success status or missing data: status=%s email=%s ebook_id=%s",
                       status, email, ebook_id)
        return _response(200, {"message": "ignored"})

    flutterwave_reference = str(data.get("id"))

    try:
        dynamodb_service.mark_payment_paid(
            email=email,
            ebook_id=ebook_id,
            tx_ref=tx_ref,
            flutterwave_reference=flutterwave_reference,
        )

        # Auto-add purchaser to newsletter
        try:
            newsletter_service.add_subscriber(email, source="purchase")
        except Exception as exc:
            logger.exception("Failed to add purchaser to newsletter: %s", exc)

        # Generate secure download token and store it
        token_payload = security.generate_download_token(email=email, ebook_id=ebook_id)
        dynamodb_service.create_download_token_record(token_payload)

        # Generate short-lived S3 download URL
        download_url = s3_service.generate_download_url(ebook_id=ebook_id)

        if download_url:
            # Send purchase confirmation and download link emails
            try:
                email_service.send_purchase_confirmation(email, ebook_id)
            except Exception as exc:
                logger.exception("Failed to send purchase confirmation email: %s", exc)

            try:
                email_service.send_download_link(email, ebook_id, download_url)
            except Exception as exc:
                logger.exception("Failed to send download link email: %s", exc)

        return _response(200, {"message": "ok"})

    except Exception as exc:
        logger.exception("Error handling Flutterwave webhook: %s", exc)
        return _response(500, {"error": "Internal server error"})

