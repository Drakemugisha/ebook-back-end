import os
import logging
from typing import Dict, Any, List, Optional

import boto3
from boto3.dynamodb.conditions import Key, Attr


logger = logging.getLogger()
logger.setLevel(logging.INFO)


_dynamodb = boto3.resource("dynamodb")
_table_name = os.environ.get("DYNAMODB_TABLE", "purchases")
_table = _dynamodb.Table(_table_name)


def _purchase_pk(email: str, ebook_id: str) -> str:
    return f"PURCHASE#{email}#{ebook_id}"


def _token_pk(token: str) -> str:
    return f"TOKEN#{token}"


def save_preorder(email: str, ebook_id: str, price: float, currency: str, tx_ref: str) -> None:
    """
    Create or update a preorder/purchase record with status 'preorder' or 'pending'.
    """
    item = {
        "pk": _purchase_pk(email, ebook_id),
        "sk": "PURCHASE",
        "email": email,
        "ebook_id": ebook_id,
        "status": "preorder",
        "price": price,
        "currency": currency,
        "tx_ref": tx_ref,
    }

    logger.info("Saving preorder item to DynamoDB: %s", item)
    _table.put_item(Item=item)


def mark_payment_paid(email: str, ebook_id: str, tx_ref: str, flutterwave_reference: str) -> None:
    """
    Mark a preorder as paid after successful Flutterwave payment.
    """
    pk = _purchase_pk(email, ebook_id)
    logger.info("Marking payment paid for %s", pk)

    _table.update_item(
        Key={"pk": pk, "sk": "PURCHASE"},
        UpdateExpression=(
            "SET #status = :paid, flutterwave_reference = :ref, "
            "paid_at = :paid_at"
        ),
        ExpressionAttributeNames={"#status": "status"},
        ExpressionAttributeValues={
            ":paid": "paid",
            ":ref": flutterwave_reference,
            ":paid_at": int(__import__("time").time()),
        },
    )


def get_purchase(email: str, ebook_id: str) -> Optional[Dict[str, Any]]:
    pk = _purchase_pk(email, ebook_id)
    resp = _table.get_item(Key={"pk": pk, "sk": "PURCHASE"})
    return resp.get("Item")


def create_download_token_record(token_payload: Dict[str, Any]) -> None:
    """
    Store a download token record.
    token_payload should contain: token, email, ebook_id, created_at, expires_at
    """
    pk = _token_pk(token_payload["token"])
    item = {
        "pk": pk,
        "sk": "TOKEN",
        **token_payload,
        "used": False,
    }

    logger.info("Creating download token record: %s", item)
    _table.put_item(Item=item)


def get_token_record(token: str) -> Optional[Dict[str, Any]]:
    pk = _token_pk(token)
    resp = _table.get_item(Key={"pk": pk, "sk": "TOKEN"})
    return resp.get("Item")


def mark_token_used(token: str) -> None:
    pk = _token_pk(token)
    logger.info("Marking token %s as used", token)
    _table.update_item(
        Key={"pk": pk, "sk": "TOKEN"},
        UpdateExpression="SET used = :true, used_at = :ts",
        ExpressionAttributeValues={
            ":true": True,
            ":ts": int(__import__("time").time()),
        },
    )


def list_unreleased_preorders() -> List[Dict[str, Any]]:
    """
    Scan for all preorder purchases that are not yet released or have no download sent.
    For simplicity, filter by status = 'paid' and attribute_not_exists(download_released).
    """
    logger.info("Scanning DynamoDB for unreleased preorders")
    resp = _table.scan(
        FilterExpression=Attr("status").eq("paid") & Attr("download_released").ne(True)
    )
    return resp.get("Items", [])


def mark_download_released(email: str, ebook_id: str) -> None:
    pk = _purchase_pk(email, ebook_id)
    logger.info("Marking download released for %s", pk)
    _table.update_item(
        Key={"pk": pk, "sk": "PURCHASE"},
        UpdateExpression="SET download_released = :true, download_released_at = :ts",
        ExpressionAttributeValues={
            ":true": True,
            ":ts": int(__import__("time").time()),
        },
    )

