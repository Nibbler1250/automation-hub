"""Telegram Bot API client for fiscal alerts."""

import logging

import httpx

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


class TelegramClient:
    """Reusable client for sending Telegram bot messages."""

    def __init__(self, bot_token: str, chat_id: str) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id

    async def send(
        self,
        text: str,
        parse_mode: str = "Markdown",
    ) -> None:
        """Send a message via Telegram bot API."""
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram credentials not configured, skipping")
            return

        # Telegram max 4096 chars
        if len(text) > 4000:
            text = text[:3997] + "..."

        url = TELEGRAM_API.format(token=self.bot_token)
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code != 200:
                    body = resp.json()
                    logger.error(
                        "Telegram error %d: %s",
                        resp.status_code,
                        body.get("description", resp.text),
                    )
                else:
                    logger.info("Telegram message sent to chat %s", self.chat_id)
        except httpx.RequestError as e:
            logger.error("Telegram request error: %s", e)

    async def send_fiscal_alert(
        self,
        facture: dict,
        reasons: list[str],
        email_subject: str = "",
    ) -> None:
        """Send a formatted fiscal invoice alert."""
        fournisseur = facture.get("fournisseur", "Inconnu")
        montant = facture.get("montant", 0)
        date = facture.get("date", "N/A")
        categorie = facture.get("categorie", "Non classée")
        confidence = facture.get("confidence")
        company = facture.get("company_id", "?")

        conf_str = f"{confidence:.0%}" if confidence else "N/A"
        reasons_str = "\n".join(f"  • {r}" for r in reasons)

        text = (
            f"🧾 *Nouvelle facture — Action requise*\n\n"
            f"*Fournisseur:* {fournisseur}\n"
            f"*Montant:* {montant:.2f} $\n"
            f"*Date:* {date}\n"
            f"*Catégorie:* {categorie}\n"
            f"*Confiance AI:* {conf_str}\n"
            f"*Société:* {company}\n"
        )

        if email_subject:
            text += f"*Courriel:* {email_subject}\n"

        text += f"\n⚠️ *Raison(s):*\n{reasons_str}"

        await self.send(text)

    async def send_scan_summary(
        self,
        total_processed: int,
        total_skipped: int,
        total_errors: int,
        alerts_sent: int,
    ) -> None:
        """Send a summary after Gmail scan completes."""
        if total_processed == 0 and total_errors == 0:
            return  # Nothing to report

        text = (
            f"📬 *Scan Gmail fiscal terminé*\n\n"
            f"✅ Traitées: {total_processed}\n"
            f"⏭️ Déjà vues: {total_skipped}\n"
        )
        if total_errors:
            text += f"❌ Erreurs: {total_errors}\n"
        if alerts_sent:
            text += f"🔔 Alertes envoyées: {alerts_sent}\n"

        await self.send(text)
