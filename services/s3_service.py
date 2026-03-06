import os
import logging
from typing import Optional

import boto3


logger = logging.getLogger()
logger.setLevel(logging.INFO)


_s3_client = boto3.client("s3")
_bucket_name = os.environ.get("S3_BUCKET_NAME")


def get_ebook_key(ebook_id: str) -> str:
    """
    Derive the S3 object key for the ebook from its id.
    This can be adapted to your storage scheme.
    """
    # Example: store as ebooks/<ebook_id>.pdf
    return f"ebooks/{ebook_id}.pdf"


def generate_download_url(ebook_id: str, expires_in: int = 300) -> Optional[str]:
    """
    Generate a presigned URL valid for `expires_in` seconds (default 5 minutes).
    """
    if not _bucket_name:
        logger.error("S3_BUCKET_NAME is not configured")
        return None

    key = get_ebook_key(ebook_id)
    logger.info("Generating presigned URL for bucket=%s key=%s", _bucket_name, key)

    try:
        url = _s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": _bucket_name, "Key": key},
            ExpiresIn=expires_in,
        )
        return url
    except Exception as exc:
        logger.exception("Failed to generate presigned URL: %s", exc)
        return None

