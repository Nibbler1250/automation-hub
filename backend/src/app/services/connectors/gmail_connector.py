"""Gmail connector - fetches emails and detects invoices via Google API."""

from __future__ import annotations

import base64
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from app.services.connectors.base import ConnectorBase, ConnectorItem

logger = logging.getLogger(__name__)

try:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    GMAIL_AVAILABLE = True
except ImportError:
    GMAIL_AVAILABLE = False

# Invoice vendor detection patterns
INVOICE_VENDORS: dict[str, dict[str, Any]] = {
    "hydro-quebec": {"patterns": ["hydro-quebec", "hydroquebec"], "category": "hydro"},
    "bell": {"patterns": ["bell.ca", "bell canada"], "category": "telecom"},
    "telus": {"patterns": ["telus.com", "telus mobility"], "category": "telecom"},
    "videotron": {"patterns": ["videotron.com", "videotron.ca"], "category": "telecom"},
    "intact": {"patterns": ["intact.net", "intactassurance"], "category": "assurance"},
    "belairdirect": {"patterns": ["belairdirect.com"], "category": "assurance"},
    "netflix": {"patterns": ["netflix.com"], "category": "streaming"},
    "spotify": {"patterns": ["spotify.com"], "category": "streaming"},
    "disney": {"patterns": ["disneyplus.com", "disney+"], "category": "streaming"},
    "youtube": {"patterns": ["youtube.com", "youtube premium"], "category": "streaming"},
    "crave": {"patterns": ["crave.ca", "cravetv"], "category": "streaming"},
    "amazon": {"patterns": ["amazon.ca", "amazon.com"], "category": "magasinage"},
    "apple": {"patterns": ["apple.com", "itunes"], "category": "logiciel"},
    "google": {"patterns": ["google.com", "google cloud"], "category": "logiciel"},
    "microsoft": {"patterns": ["microsoft.com", "office365"], "category": "logiciel"},
    "anthropic": {"patterns": ["anthropic.com", "stripe.com/anthropic"], "category": "logiciel"},
    "openai": {"patterns": ["openai.com"], "category": "logiciel"},
    "github": {"patterns": ["github.com"], "category": "logiciel"},
    "gitlab": {"patterns": ["gitlab.com"], "category": "logiciel"},
    "jetbrains": {"patterns": ["jetbrains.com"], "category": "logiciel"},
    "digitalocean": {"patterns": ["digitalocean.com"], "category": "hebergement"},
    "aws": {"patterns": ["amazonaws.com", "aws.amazon.com"], "category": "hebergement"},
    "cloudflare": {"patterns": ["cloudflare.com"], "category": "hebergement"},
    "vercel": {"patterns": ["vercel.com"], "category": "hebergement"},
    "bmo": {"patterns": ["bmo.com", "banque de montreal"], "category": "banque"},
    "desjardins": {"patterns": ["desjardins.com"], "category": "banque"},
    "td": {"patterns": ["td.com", "tdcanadatrust"], "category": "banque"},
    "rbc": {"patterns": ["rbc.com", "royalbank"], "category": "banque"},
    "tangerine": {"patterns": ["tangerine.ca"], "category": "banque"},
    "costco": {"patterns": ["costco.ca", "costco.com"], "category": "magasinage"},
    "walmart": {"patterns": ["walmart.ca", "walmart.com"], "category": "magasinage"},
    "ikea": {"patterns": ["ikea.com", "ikea.ca"], "category": "magasinage"},
    "home-depot": {"patterns": ["homedepot.ca", "homedepot.com"], "category": "maison"},
    "rona": {"patterns": ["rona.ca"], "category": "maison"},
    "dollarama": {"patterns": ["dollarama.com"], "category": "magasinage"},
    "uber": {"patterns": ["uber.com"], "category": "transport"},
    "uber-eats": {"patterns": ["ubereats.com"], "category": "restaurant"},
    "doordash": {"patterns": ["doordash.com"], "category": "restaurant"},
    "skip": {"patterns": ["skipthedishes.com"], "category": "restaurant"},
    "pharmaprix": {"patterns": ["pharmaprix.ca", "shoppersdrugmart"], "category": "sante"},
    "jean-coutu": {"patterns": ["jeancoutu.com"], "category": "sante"},
    "petro-canada": {"patterns": ["petro-canada.ca"], "category": "essence"},
    "esso": {"patterns": ["esso.ca"], "category": "essence"},
    "shell": {"patterns": ["shell.ca", "shell.com"], "category": "essence"},
    "energir": {"patterns": ["energir.com", "gazmetro"], "category": "gaz"},
    "communauto": {"patterns": ["communauto.com"], "category": "transport"},
    "stm": {"patterns": ["stm.info"], "category": "transport"},
    "revenu-quebec": {"patterns": ["revenuquebec.ca"], "category": "gouvernement"},
    "arc": {"patterns": ["canada.ca/revenue", "cra-arc"], "category": "gouvernement"},
    "saaq": {"patterns": ["saaq.gouv.qc.ca"], "category": "gouvernement"},
}

# Patterns that indicate an email is likely an invoice/receipt
INVOICE_KEYWORDS = [
    "facture",
    "invoice",
    "receipt",
    "recu",
    "payment",
    "paiement",
    "confirmation de commande",
    "order confirmation",
    "montant",
    "amount",
    "total",
    "charge",
]

# Amount extraction patterns
AMOUNT_PATTERNS = [
    r"\$\s*(\d{1,6}[.,]\d{2})",
    r"(\d{1,6}[.,]\d{2})\s*\$",
    r"(?:total|montant|amount|charge)[:\s]*\$?\s*(\d{1,6}[.,]\d{2})",
    r"CAD\s*(\d{1,6}[.,]\d{2})",
]


class GmailConnector(ConnectorBase):
    """Gmail connector using Google API."""

    @property
    def connector_type(self) -> str:
        return "gmail"

    def get_config_schema(self) -> dict[str, Any]:
        """Return JSON Schema for Gmail connector configuration."""
        return {
            "type": "object",
            "required": ["client_id", "client_secret", "refresh_token"],
            "properties": {
                "client_id": {
                    "type": "string",
                    "title": "Client ID",
                    "description": "Google OAuth2 Client ID",
                },
                "client_secret": {
                    "type": "string",
                    "title": "Client Secret",
                    "description": "Google OAuth2 Client Secret",
                    "format": "password",
                },
                "refresh_token": {
                    "type": "string",
                    "title": "Refresh Token",
                    "description": "Google OAuth2 Refresh Token",
                    "format": "password",
                },
                "labels": {
                    "type": "array",
                    "title": "Labels",
                    "description": "Gmail labels to scan (default: INBOX)",
                    "items": {"type": "string"},
                    "default": ["INBOX"],
                },
                "scan_days_back": {
                    "type": "integer",
                    "title": "Scan Days Back",
                    "description": "Number of days to look back for emails",
                    "default": 30,
                    "minimum": 1,
                    "maximum": 365,
                },
            },
        }

    async def test_connection(self, config: dict) -> dict[str, Any]:
        """Test Gmail API connection with provided credentials."""
        if not GMAIL_AVAILABLE:
            return {
                "success": False,
                "error": "Gmail dependencies not installed. "
                "Install google-auth and google-api-python-client.",
            }

        try:
            service = self._build_service(config)
            profile = service.users().getProfile(userId="me").execute()
            return {
                "success": True,
                "email": profile.get("emailAddress"),
                "messages_total": profile.get("messagesTotal"),
            }
        except Exception as e:
            logger.exception("Gmail connection test failed")
            return {"success": False, "error": str(e)}

    async def fetch_items(
        self, config: dict, since: datetime | None = None
    ) -> list[ConnectorItem]:
        """Fetch emails from Gmail and detect invoices."""
        if not GMAIL_AVAILABLE:
            raise RuntimeError(
                "Gmail dependencies not installed. "
                "Install google-auth and google-api-python-client."
            )

        service = self._build_service(config)
        scan_days = config.get("scan_days_back", 30)
        labels = config.get("labels", ["INBOX"])

        if since is None:
            since = datetime.now(timezone.utc) - timedelta(days=scan_days)

        query = f"after:{since.strftime('%Y/%m/%d')}"

        items: list[ConnectorItem] = []
        for label in labels:
            messages = self._list_messages(service, query=query, label=label)
            for msg_meta in messages:
                msg = (
                    service.users()
                    .messages()
                    .get(userId="me", id=msg_meta["id"], format="full")
                    .execute()
                )
                item = self._parse_message(msg)
                if item:
                    items.append(item)

        return items

    def _build_service(self, config: dict) -> Any:
        """Build Gmail API service from config credentials."""
        creds = Credentials(
            token=None,
            refresh_token=config["refresh_token"],
            token_uri="https://oauth2.googleapis.com/token",
            client_id=config["client_id"],
            client_secret=config["client_secret"],
            scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        )
        return build("gmail", "v1", credentials=creds)

    def _list_messages(
        self, service: Any, query: str, label: str, max_results: int = 200
    ) -> list[dict]:
        """List messages matching query and label."""
        results = (
            service.users()
            .messages()
            .list(
                userId="me",
                q=query,
                labelIds=[label],
                maxResults=max_results,
            )
            .execute()
        )
        return results.get("messages", [])

    def _parse_message(self, msg: dict) -> ConnectorItem | None:
        """Parse a Gmail message into a ConnectorItem."""
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}

        sender = headers.get("from", "")
        subject = headers.get("subject", "")
        date_str = headers.get("date", "")
        msg_id = msg.get("id", "")

        # Parse date
        msg_date = self._parse_date(date_str)

        # Get body text
        body = self._extract_body(msg["payload"])

        # Detect vendor and invoice
        vendor_info = self._detect_vendor(sender, subject, body)
        amount = self._extract_amount(subject + " " + body)

        # Detect attachments
        attachments = self._extract_attachment_names(msg["payload"])

        # Determine item type
        is_invoice = vendor_info is not None or amount is not None
        for keyword in INVOICE_KEYWORDS:
            if keyword in subject.lower() or keyword in body[:500].lower():
                is_invoice = True
                break

        item_type = "invoice" if is_invoice else "email"
        category = vendor_info["category"] if vendor_info else None

        return ConnectorItem(
            source_id=msg_id,
            title=subject,
            content=body[:2000],  # Truncate body
            sender=sender,
            date=msg_date,
            amount=amount,
            currency="CAD",
            category=category,
            attachments=attachments,
            metadata={
                "gmail_id": msg_id,
                "thread_id": msg.get("threadId"),
                "label_ids": msg.get("labelIds", []),
                "vendor": vendor_info["name"] if vendor_info else None,
            },
            item_type=item_type,
        )

    def _detect_vendor(
        self, sender: str, subject: str, body: str
    ) -> dict[str, str] | None:
        """Detect vendor from sender, subject, or body."""
        combined = (sender + " " + subject + " " + body[:500]).lower()
        for vendor_name, info in INVOICE_VENDORS.items():
            for pattern in info["patterns"]:
                if pattern in combined:
                    return {"name": vendor_name, "category": info["category"]}
        return None

    def _extract_amount(self, text: str) -> float | None:
        """Extract monetary amount from text."""
        for pattern in AMOUNT_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount_str = match.group(1).replace(",", ".")
                try:
                    return float(amount_str)
                except ValueError:
                    continue
        return None

    def _extract_body(self, payload: dict) -> str:
        """Extract plain text body from message payload."""
        if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")

        parts = payload.get("parts", [])
        for part in parts:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode(
                    "utf-8", errors="replace"
                )
            # Recurse into multipart
            if part.get("parts"):
                result = self._extract_body(part)
                if result:
                    return result

        return ""

    def _extract_attachment_names(self, payload: dict) -> list[str]:
        """Extract attachment filenames from message payload."""
        names: list[str] = []
        parts = payload.get("parts", [])
        for part in parts:
            filename = part.get("filename")
            if filename:
                names.append(filename)
            if part.get("parts"):
                names.extend(self._extract_attachment_names(part))
        return names

    def _parse_date(self, date_str: str) -> datetime:
        """Parse email date string into datetime."""
        from email.utils import parsedate_to_datetime

        try:
            return parsedate_to_datetime(date_str)
        except Exception:
            return datetime.now(timezone.utc)
