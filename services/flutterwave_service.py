import os
import logging
from typing import Dict, Any

import requests


logger = logging.getLogger()
logger.setLevel(logging.INFO)


FLW_BASE_URL = os.environ.get("FLUTTERWAVE_BASE_URL", "https://api.flutterwave.com/v3")
FLW_SECRET_KEY = os.environ.get("FLUTTERWAVE_SECRET_KEY", "")
FLW_PUBLIC_KEY = os.environ.get("FLUTTERWAVE_PUBLIC_KEY", "")
FLW_WEBHOOK_SECRET = os.environ.get("FLUTTERWAVE_WEBHOOK_SECRET", "")


def _auth_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {FLW_SECRET_KEY}",
        "Content-Type": "application/json",
    }


def create_checkout_session(
    email: str,
    amount: float,
    currency: str,
    tx_ref: str,
    redirect_url: str,
    ebook_id: str,
) -> Dict[str, Any]:
    """
    Create a Flutterwave payment link / checkout session in sandbox mode (depending on keys).
    """
    url = f"{FLW_BASE_URL}/payments"
    payload: Dict[str, Any] = {
        "tx_ref": tx_ref,
        "amount": amount,
        "currency": currency,
        "redirect_url": redirect_url,
        "customer": {"email": email},
        "meta": {"ebook_id": ebook_id, "email": email},
    }

    logger.info("Creating Flutterwave checkout session for tx_ref=%s", tx_ref)
    resp = requests.post(url, json=payload, headers=_auth_headers(), timeout=30)
    resp.raise_for_status()
    data = resp.json()

    logger.info("Flutterwave create payment response: %s", data)
    return data


def verify_webhook(headers: Dict[str, str], body_raw: bytes) -> bool:
    """
    Verify Flutterwave webhook using the verif-hash header.
    """
    if not FLW_WEBHOOK_SECRET:
        logger.error("FLUTTERWAVE_WEBHOOK_SECRET not configured; webhook verification fails.")
        return False

    received_hash = headers.get("verif-hash") or headers.get("Verif-Hash")
    if not received_hash:
        logger.error("Missing verif-hash header from Flutterwave webhook.")
        return False

    if received_hash != FLW_WEBHOOK_SECRET:
        logger.error("Invalid Flutterwave webhook hash.")
        return False

    return True

