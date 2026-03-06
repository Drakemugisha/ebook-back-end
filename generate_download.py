import json
import logging
from typing import Any, Dict

from services import dynamodb_service
from services import s3_service
from utils import security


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
    Generate a secure download URL.
    Accepts either:
      - queryStringParameters.token
      - or queryStringParameters.email + queryStringParameters.ebook_id
    """
    params = event.get("queryStringParameters") or {}

    token = (params.get("token") or "").strip()
    email = (params.get("email") or "").strip().lower()
    ebook_id = (params.get("ebook_id") or "").strip()

    if token:
        # Lookup token record and validate
        token_record = dynamodb_service.get_token_record(token)
        if not security.validate_token_record(token_record):
            return _response(400, {"error": "Invalid or expired token"})

        ebook_id = token_record.get("ebook_id")
        if not ebook_id:
            return _response(400, {"error": "Token missing ebook_id"})

        download_url = s3_service.generate_download_url(ebook_id=ebook_id)
        if not download_url:
            return _response(500, {"error": "Could not generate download URL"})

        # Optionally mark token as used (one-time download)
        try:
            dynamodb_service.mark_token_used(token)
        except Exception as exc:
            logger.exception("Failed to mark token used: %s", exc)

        return _response(200, {"download_url": download_url})

    # Fallback: email + ebook_id flow
    if not email or not ebook_id:
        return _response(400, {"error": "token or (email and ebook_id) are required"})

    purchase = dynamodb_service.get_purchase(email, ebook_id)
    if not purchase or purchase.get("status") != "paid":
        return _response(404, {"error": "No paid purchase found"})

    # Create a fresh token record to track download
    token_payload = security.generate_download_token(email=email, ebook_id=ebook_id)
    dynamodb_service.create_download_token_record(token_payload)

    download_url = s3_service.generate_download_url(ebook_id=ebook_id)
    if not download_url:
        return _response(500, {"error": "Could not generate download URL"})

    return _response(
        200,
        {
            "download_url": download_url,
            "token": token_payload["token"],
        },
    )

