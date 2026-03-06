import json
import logging
from typing import Any, Dict

from services import dynamodb_service
from services import s3_service
from services import email_service
from utils import security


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
    Admin-only Lambda to release preorders:
      - Finds all paid purchases without download_released flag
      - Generates download tokens and signed URLs
      - Sends preorder release emails
      - Marks purchases as download_released
    """
    try:
        preorders = dynamodb_service.list_unreleased_preorders()
        logger.info("Found %d unreleased preorders", len(preorders))

        processed = []
        for preorder in preorders:
            email = preorder.get("email")
            ebook_id = preorder.get("ebook_id")
            if not email or not ebook_id:
                continue

            # Create token record (mainly for audit and future validation)
            token_payload = security.generate_download_token(email=email, ebook_id=ebook_id)
            dynamodb_service.create_download_token_record(token_payload)

            download_url = s3_service.generate_download_url(ebook_id=ebook_id)
            if not download_url:
                logger.error("Could not generate download URL for ebook_id=%s", ebook_id)
                continue

            try:
                email_service.send_preorder_release_notification(email, ebook_id, download_url)
            except Exception as exc:
                logger.exception("Failed to send preorder release email: %s", exc)
                continue

            dynamodb_service.mark_download_released(email=email, ebook_id=ebook_id)
            processed.append({"email": email, "ebook_id": ebook_id})

        return _response(
            200,
            {
                "processed_count": len(processed),
                "processed": processed,
            },
        )
    except Exception as exc:
        logger.exception("Error releasing preorders: %s", exc)
        return _response(500, {"error": "Internal server error"})

