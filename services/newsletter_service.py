import os
import logging
import time
from typing import List, Optional

import boto3


logger = logging.getLogger()
logger.setLevel(logging.INFO)


_dynamodb = boto3.resource("dynamodb")
_table_name = os.environ.get("DYNAMODB_NEWSLETTER_TABLE", "newsletter_subscribers")
_table = _dynamodb.Table(_table_name)


def add_subscriber(email: str, source: Optional[str] = None) -> bool:
    """
    Add an email to the newsletter table. Idempotent (overwrites if exists).
    source: optional label e.g. 'signup', 'purchase', 'preorder', 'admin'
    Returns True if added/updated.
    """
    email = (email or "").strip().lower()
    if not email:
        return False

    item = {
        "email": email,
        "subscribed_at": int(time.time()),
        "source": source or "signup",
    }
    logger.info("Adding newsletter subscriber: %s source=%s", email, item.get("source"))
    _table.put_item(Item=item)
    return True


def get_subscriber(email: str) -> Optional[dict]:
    """Return subscriber record if present."""
    email = (email or "").strip().lower()
    if not email:
        return None
    resp = _table.get_item(Key={"email": email})
    return resp.get("Item")


def list_all_subscribers() -> List[dict]:
    """Return all newsletter subscribers (full scan). Use for admin broadcast."""
    items: List[dict] = []
    resp = _table.scan()
    items.extend(resp.get("Items", []))
    while "LastEvaluatedKey" in resp:
        resp = _table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
        items.extend(resp.get("Items", []))
    return items
