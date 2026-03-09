import json
import logging
import os
import time
from typing import Any, Dict

from services import dynamodb_service
from services import flutterwave_service
from services import email_service
from services import newsletter_service


logger = logging.getLogger()
logger.setLevel(logging.INFO)


DEFAULT_CURRENCY = os.environ.get("EBOOK_CURRENCY", "USD")
DEFAULT_PRICE = float(os.environ.get("EBOOK_PRICE", "10.0"))
REDIRECT_URL = os.environ.get("FLUTTERWAVE_REDIRECT_URL", "https://example.com/payment-complete")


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
    Lambda handler for creating a Flutterwave checkout session.
    Expects JSON body: { "email": "...", "ebook_id": "..." }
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
    ebook_id = (data.get("ebook_id") or "").strip()

    if not email or not ebook_id:
        return _response(400, {"error": "email and ebook_id are required"})

    amount = float(data.get("amount") or DEFAULT_PRICE)
    currency = data.get("currency") or DEFAULT_CURRENCY
    tx_ref = f"ebook-{ebook_id}-{int(time.time())}"

    try:
        flw_resp = flutterwave_service.create_checkout_session(
            email=email,
            amount=amount,
            currency=currency,
            tx_ref=tx_ref,
            redirect_url=REDIRECT_URL,
            ebook_id=ebook_id,
        )

        # Extract checkout URL from Flutterwave response
        checkout_url = None
        if isinstance(flw_resp, dict):
            # Typical structure: { status, message, data: { link: "..." } }
            data_obj = flw_resp.get("data") or {}
            checkout_url = data_obj.get("link")

        if not checkout_url:
            logger.error("Unable to determine checkout URL from Flutterwave response: %s", flw_resp)
            return _response(502, {"error": "Unable to create payment session"})

        # Save preorder in DynamoDB
        dynamodb_service.save_preorder(
            email=email,
            ebook_id=ebook_id,
            price=amount,
            currency=currency,
            tx_ref=tx_ref,
        )

        # Auto-add to newsletter (preorder = subscriber)
        try:
            newsletter_service.add_subscriber(email, source="preorder")
        except Exception as exc:
            logger.exception("Failed to add preorder to newsletter: %s", exc)

        # Send preorder confirmation email
        try:
            email_service.send_preorder_confirmation(email, ebook_id)
        except Exception as exc:
            logger.exception("Failed to send preorder confirmation email: %s", exc)

        return _response(
            200,
            {
                "checkout_url": checkout_url,
                "tx_ref": tx_ref,
            },
        )
    except Exception as exc:
        logger.exception("Error creating payment: %s", exc)
        return _response(500, {"error": "Internal server error"})

