"""Gmail email service for invoice scanning."""

import base64
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

GMAIL_TOKEN_PATH = os.path.expanduser(
    os.environ.get("GMAIL_TOKEN_PATH", "~/.config/automation-hub/gmail/token.json")
)
GMAIL_CREDENTIALS_PATH = os.path.expanduser(
    os.environ.get("GMAIL_CREDENTIALS_PATH", "~/.config/automation-hub/gmail/credentials.json")
)


def _get_gmail_service():
    """Build Gmail API service using stored OAuth token."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = None
    if Path(GMAIL_TOKEN_PATH).exists():
        creds = Credentials.from_authorized_user_file(
            GMAIL_TOKEN_PATH,
            ["https://www.googleapis.com/auth/gmail.readonly"],
        )

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(GMAIL_TOKEN_PATH, "w") as f:
                f.write(creds.to_json())
        else:
            raise RuntimeError(
                "Gmail token invalide. Re-authentifier."
            )

    return build("gmail", "v1", credentials=creds)


class EmailService:
    """Service for scanning Gmail for invoices."""

    def __init__(self) -> None:
        self._service = None

    def _get_service(self):
        if self._service is None:
            self._service = _get_gmail_service()
        return self._service

    async def is_available(self) -> bool:
        """Check if Gmail API is accessible."""
        try:
            svc = self._get_service()
            svc.users().getProfile(userId="me").execute()
            return True
        except Exception as e:
            logger.error("Gmail not available: %s", e)
            return False

    async def get_invoice_stats(self) -> dict[str, Any]:
        """Get basic invoice email stats."""
        try:
            svc = self._get_service()
            result = svc.users().messages().list(
                userId="me",
                q="has:attachment (facture OR invoice OR recu)",
                maxResults=10,
            ).execute()
            count = result.get("resultSizeEstimate", 0)
            return {
                "totals": {
                    "total_invoices": count,
                    "unpaid_count": 0,
                    "unpaid_amount": 0,
                    "paid_count": count,
                }
            }
        except Exception as e:
            logger.error("Gmail stats error: %s", e)
            return {"totals": {}}

    async def scan_for_invoices(
        self,
        query: str = "has:attachment (facture OR invoice) newer_than:7d",
        max_results: int = 10,
    ) -> list[dict[str, Any]]:
        """Scan Gmail for invoice emails, return list with attachments."""
        svc = self._get_service()
        results = svc.users().messages().list(
            userId="me",
            q=query,
            maxResults=max_results,
        ).execute()

        messages = results.get("messages", [])
        invoices = []

        for msg_ref in messages:
            msg = svc.users().messages().get(
                userId="me",
                id=msg_ref["id"],
                format="full",
            ).execute()

            headers = {
                h["name"].lower(): h["value"]
                for h in msg.get("payload", {}).get("headers", [])
            }

            invoice = {
                "email_id": msg_ref["id"],
                "subject": headers.get("subject", ""),
                "from": headers.get("from", ""),
                "date": headers.get("date", ""),
                "snippet": msg.get("snippet", ""),
                "attachments": [],
            }

            # Extract attachments
            parts = msg.get("payload", {}).get("parts", [])
            for part in parts:
                filename = part.get("filename", "")
                if not filename:
                    continue
                mime = part.get("mimeType", "")
                if mime not in (
                    "application/pdf",
                    "image/jpeg",
                    "image/png",
                    "image/webp",
                ):
                    continue

                att_id = (
                    part.get("body", {}).get("attachmentId")
                )
                if att_id:
                    att = svc.users().messages().attachments().get(
                        userId="me",
                        messageId=msg_ref["id"],
                        id=att_id,
                    ).execute()
                    data = base64.urlsafe_b64decode(
                        att["data"]
                    )
                    invoice["attachments"].append({
                        "filename": filename,
                        "mime_type": mime,
                        "data": data,
                        "size": len(data),
                    })

            if invoice["attachments"]:
                invoices.append(invoice)

        logger.info(
            "Gmail scan: found %d emails with attachments",
            len(invoices),
        )
        return invoices


_email_service: EmailService | None = None


def get_email_service() -> EmailService:
    """Get singleton EmailService instance."""
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service
