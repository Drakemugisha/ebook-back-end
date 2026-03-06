import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Tuple, Dict, Any


TOKEN_TTL_HOURS = 24


def generate_secure_token(length: int = 32) -> str:
    """
    Generate a cryptographically secure random token.
    """
    return secrets.token_urlsafe(length)


def generate_download_token(email: str, ebook_id: str) -> Dict[str, Any]:
    """
    Generate a token payload for a download link that expires in TOKEN_TTL_HOURS.
    """
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=TOKEN_TTL_HOURS)

    token = generate_secure_token()

    return {
        "token": token,
        "email": email,
        "ebook_id": ebook_id,
        "created_at": int(now.timestamp()),
        "expires_at": int(expires_at.timestamp()),
    }


def is_token_expired(expires_at_ts: int) -> bool:
    """
    Check if a token is expired given its expiry timestamp (UTC, seconds).
    """
    now_ts = int(datetime.now(timezone.utc).timestamp())
    return now_ts > expires_at_ts


def validate_token_record(token_record: Dict[str, Any]) -> bool:
    """
    Basic validation that a token record is still valid and not expired or marked used.
    """
    if not token_record:
        return False

    if token_record.get("used"):
        return False

    expires_at = token_record.get("expires_at")
    if not isinstance(expires_at, int):
        return False

    if is_token_expired(expires_at):
        return False

    return True

