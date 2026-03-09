import os
import logging
from typing import Dict, Any

import boto3


logger = logging.getLogger()
logger.setLevel(logging.INFO)


_ses_client = boto3.client("ses")
_sender = os.environ.get("SES_EMAIL_SENDER")


def _send_email(recipient: str, subject: str, body_text: str, body_html: str | None = None) -> Dict[str, Any]:
    if not _sender:
        raise RuntimeError("SES_EMAIL_SENDER is not configured")

    body: Dict[str, Any] = {"Text": {"Data": body_text}}
    if body_html:
        body["Html"] = {"Data": body_html}

    logger.info("Sending email via SES to=%s subject=%s", recipient, subject)
    resp = _ses_client.send_email(
        Source=_sender,
        Destination={"ToAddresses": [recipient]},
        Message={
            "Subject": {"Data": subject},
            "Body": body,
        },
    )
    return resp


def send_preorder_confirmation(email: str, ebook_id: str) -> Dict[str, Any]:
    subject = "Preorder received for your ebook"
    body_text = (
        f"Hi,\n\n"
        f"Thank you for preordering ebook '{ebook_id}'. "
        f"You will receive a download link as soon as it is released.\n\n"
        f"Best regards,\n"
        f"Ebook Store"
    )
    return _send_email(email, subject, body_text)


def send_purchase_confirmation(email: str, ebook_id: str) -> Dict[str, Any]:
    subject = "Your ebook purchase is confirmed"
    body_text = (
        f"Hi,\n\n"
        f"Your payment for ebook '{ebook_id}' has been confirmed. "
        f"You will receive a secure download link shortly.\n\n"
        f"Best regards,\n"
        f"Ebook Store"
    )
    return _send_email(email, subject, body_text)


def send_download_link(email: str, ebook_id: str, download_url: str) -> Dict[str, Any]:
    subject = "Your ebook download link"
    body_text = (
        f"Hi,\n\n"
        f"Here is your secure download link for ebook '{ebook_id}':\n"
        f"{download_url}\n\n"
        f"This link will expire soon for security reasons.\n\n"
        f"Best regards,\n"
        f"Ebook Store"
    )
    body_html = (
        f"<p>Hi,</p>"
        f"<p>Here is your secure download link for ebook '<strong>{ebook_id}</strong>':</p>"
        f"<p><a href=\"{download_url}\">{download_url}</a></p>"
        f"<p>This link will expire soon for security reasons.</p>"
        f"<p>Best regards,<br/>Ebook Store</p>"
    )
    return _send_email(email, subject, body_text, body_html)


def send_newsletter_subscription_confirmation(email: str) -> Dict[str, Any]:
    subject = "You're subscribed to our newsletter"
    body_text = (
        "Hi,\n\n"
        "You have successfully subscribed to our newsletter. "
        "We'll send you updates and news from time to time.\n\n"
        "Best regards,\n"
        "Ebook Store"
    )
    body_html = (
        "<p>Hi,</p>"
        "<p>You have successfully subscribed to our newsletter. "
        "We'll send you updates and news from time to time.</p>"
        "<p>Best regards,<br/>Ebook Store</p>"
    )
    return _send_email(email, subject, body_text, body_html)


def send_newsletter_broadcast(recipient: str, subject: str, body_text: str, body_html: str | None = None) -> Dict[str, Any]:
    """Send a custom newsletter message to one recipient (used by admin broadcast)."""
    return _send_email(recipient, subject, body_text, body_html)


def send_preorder_release_notification(email: str, ebook_id: str, download_url: str) -> Dict[str, Any]:
    subject = "Your preordered ebook is now available"
    body_text = (
        f"Hi,\n\n"
        f"Great news! Your preordered ebook '{ebook_id}' is now available.\n"
        f"Download it securely using this link:\n"
        f"{download_url}\n\n"
        f"This link will expire soon for security reasons.\n\n"
        f"Best regards,\n"
        f"Ebook Store"
    )
    body_html = (
        f"<p>Hi,</p>"
        f"<p>Great news! Your preordered ebook '<strong>{ebook_id}</strong>' is now available.</p>"
        f"<p>Download it securely using this link:</p>"
        f"<p><a href=\"{download_url}\">{download_url}</a></p>"
        f"<p>This link will expire soon for security reasons.</p>"
        f"<p>Best regards,<br/>Ebook Store</p>"
    )
    return _send_email(email, subject, body_text, body_html)

