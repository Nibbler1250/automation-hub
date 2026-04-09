"""Background automation engine that runs scheduled automations."""

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from croniter import croniter

from app.db.database import get_connection
from app.models.auto_automations import auto_automations
from app.services.automation_service import get_automations, record_automation_result
from app.services.claude_ai import get_claude_ai_service
from app.services.variable_service import get_raw_variables, resolve_variables

logger = logging.getLogger(__name__)


class AutomationEngine:
    """Background task that runs automations based on their cron schedule."""

    def __init__(self) -> None:
        self._running = False
        self._check_interval = 30  # seconds

    async def start(self) -> None:
        """Start the automation engine loop."""
        self._running = True
        logger.info("Automation engine starting (initial delay 20s)...")
        await asyncio.sleep(20)
        logger.info("Automation engine active (check interval=%ds)", self._check_interval)
        while self._running:
            try:
                await self._check_due_automations()
            except Exception as e:
                logger.error("Automation engine error: %s", e)
            await asyncio.sleep(self._check_interval)

    async def stop(self) -> None:
        """Stop the automation engine loop."""
        self._running = False
        logger.info("Automation engine stopped")

    async def _check_due_automations(self) -> None:
        """Check all active automations and run those that are due."""
        async with get_connection() as conn:
            automation_list = await get_automations(conn, active_only=True)

        now = datetime.now(timezone.utc)
        due: list[dict[str, Any]] = []

        for auto in automation_list:
            schedule = auto.get("schedule")
            if not schedule:
                continue

            try:
                if not croniter.is_valid(schedule):
                    continue
            except (ValueError, KeyError):
                continue

            last_run = auto.get("last_run_at")
            if last_run:
                if isinstance(last_run, str):
                    last_run = datetime.fromisoformat(last_run)
                if last_run.tzinfo is None:
                    last_run = last_run.replace(tzinfo=timezone.utc)
                cron = croniter(schedule, last_run)
                next_run = cron.get_next(datetime)
                if next_run.tzinfo is None:
                    next_run = next_run.replace(tzinfo=timezone.utc)
                if now >= next_run:
                    due.append(auto)
            else:
                # Never ran -> due now
                due.append(auto)

        if due:
            logger.info("Running %d due automation(s)", len(due))
            for auto in due:
                try:
                    await self._run_automation(auto)
                except Exception as e:
                    logger.error(
                        "Automation %d (%s) failed: %s",
                        auto["id"],
                        auto["name"],
                        e,
                    )

    async def _run_automation(self, automation: dict[str, Any]) -> None:
        """Execute a single automation: collect -> AI -> actions -> store result."""
        automation_id = automation["id"]
        automation_type = automation.get("automation_type", "custom")
        config = automation.get("config", {})
        if isinstance(config, str):
            try:
                config = json.loads(config)
            except json.JSONDecodeError:
                config = {}

        ai_config = automation.get("ai_config")
        if isinstance(ai_config, str):
            try:
                ai_config = json.loads(ai_config)
            except json.JSONDecodeError:
                ai_config = None

        action_config = automation.get("action_config", {})
        if isinstance(action_config, str):
            try:
                action_config = json.loads(action_config)
            except json.JSONDecodeError:
                action_config = {}

        # Resolve {{VAR_NAME}} placeholders from automation variables
        try:
            async with get_connection() as var_conn:
                raw_vars = await get_raw_variables(
                    var_conn, automation_id
                )
            if raw_vars:
                config = resolve_variables(config, raw_vars) or config
                ai_config = resolve_variables(
                    ai_config, raw_vars
                ) or ai_config
                action_config = (
                    resolve_variables(action_config, raw_vars)
                    or action_config
                )
        except Exception as e:
            logger.warning(
                "Variable resolution failed for %d: %s",
                automation_id, e,
            )

        started_at = datetime.now(timezone.utc)
        input_data: Any = None
        ai_response: Any = None
        actions_executed: list[dict[str, Any]] = []
        status = "success"
        error: str | None = None

        try:
            # Step 1: Collect data based on automation type
            input_data = await self._collect(automation_type, config)

            # Step 2: Optionally run through Claude AI
            if ai_config and input_data:
                context = json.dumps(input_data, default=str) if not isinstance(input_data, str) else input_data
                ai_service = get_claude_ai_service()

                # Load AI Skill from DB if referenced
                skill_ref = ai_config.get("skill_name") or ai_config.get("skill_id")
                skill_used = False
                if skill_ref:
                    from app.services.skill_service import get_skill, get_skill_by_name
                    async with get_connection() as skill_conn:
                        if isinstance(skill_ref, int) or str(skill_ref).isdigit():
                            skill = await get_skill(skill_conn, int(skill_ref))
                        else:
                            skill = await get_skill_by_name(skill_conn, str(skill_ref))
                    if skill:
                        # Use run_skill with full skill dict (handles preprocessing,
                        # few-shot, postprocessing, output_schema, etc.)
                        if ai_config.get("api_key"):
                            skill["api_key"] = ai_config["api_key"]
                        if ai_config.get("model"):
                            skill["model"] = ai_config["model"]
                        logger.info("Loaded AI skill '%s' for automation %d", skill["name"], automation_id)
                        ai_response = await ai_service.run_skill(skill, context)
                        skill_used = True

                if not skill_used:
                    # No skill referenced or skill not found: fall back to run_prompt
                    ai_response = await ai_service.run_prompt(ai_config, context)

            # Step 3: Execute actions
            actions_executed = await self._execute_actions(
                action_config, input_data, ai_response
            )

        except Exception as e:
            status = "failed"
            error = str(e)
            logger.error("Automation %d error: %s", automation_id, e)

        # Retry logic: if failed and retry config present, retry up to max_attempts
        retry_cfg = config.get("retry") if isinstance(config, dict) else None
        if status == "failed" and retry_cfg and isinstance(retry_cfg, dict):
            max_attempts = int(retry_cfg.get("max_attempts", 0))
            delay_seconds = int(retry_cfg.get("delay_seconds", 5))

            for attempt in range(1, max_attempts + 1):
                logger.info(
                    "Automation %d retry %d/%d (delay=%ds)",
                    automation_id, attempt, max_attempts, delay_seconds,
                )
                await asyncio.sleep(delay_seconds)

                try:
                    input_data = await self._collect(automation_type, config)
                    if ai_config and input_data:
                        context = (
                            json.dumps(input_data, default=str)
                            if not isinstance(input_data, str)
                            else input_data
                        )
                        ai_service = get_claude_ai_service()
                        ai_response = await ai_service.run_prompt(ai_config, context)
                    actions_executed = await self._execute_actions(
                        action_config, input_data, ai_response
                    )
                    status = "success"
                    error = None
                    logger.info(
                        "Automation %d succeeded on retry %d/%d",
                        automation_id, attempt, max_attempts,
                    )
                    break
                except Exception as retry_err:
                    error = f"retry {attempt}/{max_attempts}: {retry_err}"
                    logger.error(
                        "Automation %d retry %d/%d failed: %s",
                        automation_id, attempt, max_attempts, retry_err,
                    )

        finished_at = datetime.now(timezone.utc)

        # Step 4: Store result
        async with get_connection() as conn:
            await record_automation_result(conn, {
                "automation_id": automation_id,
                "started_at": started_at,
                "finished_at": finished_at,
                "status": status,
                "input_data": json.dumps(input_data, default=str) if input_data else None,
                "ai_response": json.dumps(ai_response, default=str) if ai_response else None,
                "actions_executed": json.dumps(actions_executed, default=str) if actions_executed else None,
                "error": error,
            })

    async def _collect(
        self, automation_type: str, config: dict[str, Any]
    ) -> Any:
        """Collect data based on automation type.

        Supported types:
        - email_check: Check for new emails matching criteria
        - email_parse: Parse email content
        - feed_digest: Aggregate unread feed items
        - condition_action: Evaluate a condition expression
        - custom: Return config as-is (for fully AI-driven automations)
        """
        # Route by config.type first (more specific), then automation_type
        config_type = config.get("type", "")

        if config_type == "github_issues":
            return await self._collect_github_issues(config)
        elif config_type == "gmail_monitor":
            return await self._collect_gmail_monitor(config)
        elif config_type == "shell_command":
            return await self._collect_shell_command(config)
        elif automation_type == "feed_digest":
            return await self._collect_feed_digest(config)
        elif automation_type == "email_check":
            return await self._collect_email_check(config)
        elif automation_type == "condition_action":
            return await self._collect_condition(config)
        elif automation_type == "custom":
            # If config has a command, run it
            if config.get("command"):
                return await self._collect_shell_command(config)
            return config.get("input", config)
        else:
            logger.debug("Unknown automation type '%s', using config as input", automation_type)
            return config

    async def _collect_gmail_monitor(
        self, config: dict[str, Any]
    ) -> dict[str, Any]:
        """Scan Gmail for invoice emails with attachments.

        Smart scan logic:
        - First run (no last_run_at): scan 365 days
        - Subsequent runs: scan since last successful run
        - Dedup by email_id — never reprocess same email
        - Auto-classify into personnel vs entreprise
        """
        from app.services.emails import get_email_service

        logger.info("Gmail monitor: scanning for invoices")
        service = get_email_service()

        available = await service.is_available()
        if not available:
            return {
                "status": "error",
                "message": "Gmail token expired ou non configure",
                "output": [],
            }

        # Smart query based on last scan
        base_query = config.get(
            "query",
            "has:attachment (facture OR invoice OR recu OR "
            "receipt OR payment OR T4 OR RL-1 OR feuillet)",
        )
        max_results = config.get("max_results", 50)

        # Determine scan window from last_run_at
        last_run = config.get("_last_run_at")
        if last_run:
            # Calculate days since last run, minimum 7
            from dateutil import parser as dtparser
            try:
                last_dt = dtparser.parse(str(last_run))
                delta = (
                    datetime.now(timezone.utc) - last_dt
                )
                days = max(int(delta.total_seconds() / 86400) + 1, 7)
            except Exception:
                days = 30
        else:
            # First scan — get everything
            days = 365

        query = f"{base_query} newer_than:{days}d"
        logger.info(
            "Gmail scan: query='%s' (days=%d)", query, days
        )

        invoices = await service.scan_for_invoices(
            query=query, max_results=max_results
        )

        # Dedup: check which email_ids already processed
        from app.db.database import get_connection
        from app.models.fiscal import fiscal_factures
        from app.services import fiscal_invoice_service
        from sqlalchemy import select

        async with get_connection() as conn:
            result = await conn.execute(
                select(fiscal_factures.c.email_id).where(
                    fiscal_factures.c.email_id.isnot(None)
                )
            )
            processed_ids = {
                r[0] for r in result.fetchall()
            }

        logger.info(
            "Gmail scan: %d emails found, %d already processed",
            len(invoices), len(processed_ids),
        )

        # Auto-classify company_id based on sender
        entreprise_senders = {
            "github", "anthropic", "railway", "stripe",
            "vercel", "supabase", "digitalocean", "aws",
            "google cloud", "azure", "heroku", "netlify",
        }

        processed = []
        skipped = 0

        for inv in invoices:
            email_id = inv.get("email_id", "")

            # Skip already processed
            if email_id in processed_ids:
                skipped += 1
                continue

            # Auto-detect company_id from sender
            from_lower = inv.get("from", "").lower()
            subj_lower = inv.get("subject", "").lower()
            company_id = config.get("company_id", "aiflow")

            if any(s in from_lower for s in entreprise_senders):
                company_id = "aiflow"
            elif any(
                k in from_lower or k in subj_lower
                for k in (
                    "riotinto", "rio tinto", "manulife",
                    "chiroprat", "garde", "hydro",
                    "videotron", "hypothe", "municipal",
                    "questrade", "bmo",
                )
            ):
                company_id = "personnel"

            for att in inv.get("attachments", []):
                try:
                    async with get_connection() as conn:
                        result = (
                            await fiscal_invoice_service
                            .process_document(
                                conn,
                                att["data"],
                                att["mime_type"],
                                att["filename"],
                                company_id,
                            )
                        )
                        # Tag with email metadata
                        if isinstance(result, dict) and result.get("id"):
                            await conn.execute(
                                fiscal_factures.update()
                                .where(
                                    fiscal_factures.c.id == result["id"]
                                )
                                .values(
                                    email_id=email_id,
                                    email_subject=inv.get("subject", "")[:500],
                                    attachment_filename=att["filename"][:200],
                                )
                            )
                            await conn.commit()

                        processed.append({
                            "email_subject": inv["subject"],
                            "email_from": inv["from"],
                            "filename": att["filename"],
                            "company_id": company_id,
                            "facture": result,
                        })

                        # --- Fiscal alert + RAG indexing ---
                        if isinstance(result, dict) and result.get("id"):
                            await self._post_process_facture(
                                result, inv.get("subject", ""), config
                            )

                except Exception as e:
                    logger.error(
                        "Failed to process %s: %s",
                        att["filename"], e,
                    )
                    processed.append({
                        "email_subject": inv["subject"],
                        "filename": att["filename"],
                        "error": str(e),
                    })

        count = len(processed)
        errors = sum(
            1 for p in processed if "error" in p
        )
        return {
            "status": "success" if errors == 0 else "partial",
            "message": (
                f"{count} traitee(s), {skipped} deja vu(s)"
                f"{f', {errors} erreur(s)' if errors else ''}"
            ),
            "output": processed,
        }

    # ------------------------------------------------------------------
    # Fiscal post-processing: Telegram alerts + MCP Memory indexing
    # ------------------------------------------------------------------

    def _get_telegram_client(self, config: dict[str, Any]):
        """Get a TelegramClient from config or env settings."""
        from app.services.integrations.telegram_client import TelegramClient
        from app.core.config import get_settings

        settings = get_settings()
        bot_token = config.get("telegram_bot_token") or settings.telegram_bot_token
        chat_id = config.get("telegram_chat_id") or settings.telegram_chat_id

        if not bot_token or not chat_id:
            return None
        return TelegramClient(bot_token, chat_id)

    async def _post_process_facture(
        self,
        facture: dict[str, Any],
        email_subject: str,
        config: dict[str, Any],
    ) -> None:
        """After a facture is processed: check alerts + index in RAG."""
        # 1) Evaluate alert conditions
        needs_alert = False
        alert_reasons: list[str] = []

        confidence = facture.get("confidence")
        montant = facture.get("montant") or 0
        fournisseur = facture.get("fournisseur", "")

        if confidence is not None and confidence < 0.7:
            needs_alert = True
            alert_reasons.append(f"Confiance faible: {confidence:.0%}")

        if montant and montant > 500:
            needs_alert = True
            alert_reasons.append(f"Montant élevé: {montant:.2f}$")

        if not fournisseur or fournisseur.lower() in ("unknown", "inconnu", ""):
            needs_alert = True
            alert_reasons.append("Fournisseur inconnu")

        if facture.get("status") == "needs_review":
            needs_alert = True
            alert_reasons.append("Révision manuelle requise")

        # 2) Send Telegram alert if needed
        if needs_alert:
            try:
                tg = self._get_telegram_client(config)
                if tg:
                    await tg.send_fiscal_alert(
                        facture, alert_reasons, email_subject
                    )
                    logger.info(
                        "Telegram fiscal alert sent for %s (%s)",
                        fournisseur, ", ".join(alert_reasons),
                    )
            except Exception as e:
                logger.warning("Telegram fiscal alert failed: %s", e)

        # 3) Index into MCP Memory knowledge graph
        try:
            from app.services.integrations.memory_graph import MemoryGraphClient

            memory = MemoryGraphClient()
            memory.index_facture(facture, email_subject)
        except Exception as e:
            logger.warning("Memory graph indexing failed: %s", e)

    async def _collect_github_issues(self, config: dict[str, Any]) -> dict[str, Any]:
        """Check GitHub issues using gh CLI."""
        repo = config.get("repo", "")
        state = config.get("state", "open")
        command = config.get(
            "command",
            f"gh issue list --repo {repo} --state {state} "
            f"--json number,title,state,createdAt,updatedAt,labels",
        )

        logger.info("GitHub issues check: %s (state=%s)", repo, state)
        try:
            import shlex
            cmd_parts = shlex.split(command)
            proc = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
            output = stdout.decode().strip() if stdout else "[]"

            try:
                issues = json.loads(output)
            except json.JSONDecodeError:
                issues = []

            result = {
                "repo": repo,
                "state": state,
                "issues_count": len(issues),
                "issues": issues,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if issues:
                logger.info(
                    "GitHub %s: %d %s issue(s) found",
                    repo, len(issues), state,
                )
            else:
                logger.info("GitHub %s: 0 %s issues", repo, state)

            return result

        except asyncio.TimeoutError:
            logger.error("GitHub issues check timed out for %s", repo)
            return {"repo": repo, "error": "timeout", "issues_count": 0, "issues": []}
        except Exception as e:
            logger.error("GitHub issues check failed for %s: %s", repo, e)
            return {"repo": repo, "error": str(e), "issues_count": 0, "issues": []}

    async def _collect_shell_command(self, config: dict[str, Any]) -> dict[str, Any]:
        """Run a shell command and return the output."""
        import shlex

        command = config.get("command", "")
        if not command:
            return {"error": "no command specified"}

        # Sécurité : utiliser subprocess_exec (pas shell) pour éviter l'injection
        try:
            cmd_parts = shlex.split(command)
        except ValueError as e:
            return {"error": f"Commande invalide: {e}"}

        logger.info("Running command: %s", cmd_parts[0])
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)

            output = stdout.decode().strip() if stdout else ""
            err_output = stderr.decode().strip() if stderr else ""

            # Try to parse as JSON
            try:
                parsed = json.loads(output)
            except (json.JSONDecodeError, ValueError):
                parsed = output

            return {
                "command": command,
                "exit_code": proc.returncode,
                "output": parsed,
                "stderr": err_output if err_output else None,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        except asyncio.TimeoutError:
            return {"command": command, "error": "timeout"}
        except Exception as e:
            return {"command": command, "error": str(e)}

    async def _collect_feed_digest(self, config: dict[str, Any]) -> dict[str, Any]:
        """Collect unread feed items for digest."""
        from app.services.feed_service import get_feed_digest, get_feed_items

        async with get_connection() as conn:
            digest = await get_feed_digest(conn)

            # Optionally fetch actual items
            source_id = config.get("source_id")
            project_id = config.get("project_id")
            items = await get_feed_items(
                conn,
                source_id=source_id,
                project_id=project_id,
                is_read=False,
                limit=config.get("max_items", 20),
            )

        return {
            "digest": digest,
            "items": items,
            "total_unread": sum(d.get("unread_count", 0) for d in digest),
        }

    async def _collect_email_check(self, config: dict[str, Any]) -> dict[str, Any]:
        """Check for new emails (placeholder for Gmail integration)."""
        # This would integrate with the Gmail service when available
        return {
            "status": "not_implemented",
            "message": "Email check requires Gmail integration",
            "config": config,
        }

    async def _collect_condition(self, config: dict[str, Any]) -> dict[str, Any]:
        """Evaluate a condition against current system state."""
        from app.services.alert_service import evaluate_alerts

        async with get_connection() as conn:
            triggered = await evaluate_alerts(conn)

        return {
            "alerts_triggered": len(triggered),
            "alerts": triggered,
        }

    async def _execute_actions(
        self,
        action_config: dict[str, Any],
        input_data: Any,
        ai_response: Any,
    ) -> list[dict[str, Any]]:
        """Execute configured actions based on results.

        Supported actions:
        - notify_ntfy: Send a push notification via ntfy
        - notify_telegram: Send via Telegram bot
        - webhook: POST JSON to any URL
        - create_feed_item: Save result as a feed item
        - mark_read: Mark processed feed items as read
        """
        actions = action_config.get("actions", [])
        executed: list[dict[str, Any]] = []

        for action in actions:
            action_type = action.get("type", "")
            try:
                if action_type == "notify_ntfy":
                    await self._action_notify_ntfy(action, input_data, ai_response)
                    executed.append({"type": action_type, "status": "success"})
                elif action_type == "create_feed_item":
                    await self._action_create_feed_item(action, input_data, ai_response)
                    executed.append({"type": action_type, "status": "success"})
                elif action_type == "mark_read":
                    await self._action_mark_read(action, input_data)
                    executed.append({"type": action_type, "status": "success"})
                elif action_type == "notify_telegram":
                    await self._action_notify_telegram(action, input_data, ai_response)
                    executed.append({"type": action_type, "status": "success"})
                elif action_type == "webhook":
                    result = await self._action_webhook(action, input_data, ai_response)
                    executed.append({"type": action_type, "status": "success", **result})
                else:
                    logger.debug("Unknown action type: %s", action_type)
                    executed.append({"type": action_type, "status": "skipped", "reason": "unknown type"})
            except Exception as e:
                logger.error("Action %s failed: %s", action_type, e)
                executed.append({"type": action_type, "status": "failed", "error": str(e)})

        return executed

    async def _action_notify_ntfy(
        self, action: dict[str, Any], input_data: Any, ai_response: Any
    ) -> None:
        """Send a notification via ntfy."""
        from app.services.integrations.ntfy_client import NtfyClient

        topic = action.get("topic", "automation-hub-notifications")
        title = action.get("title", "Automation Result")
        priority = action.get("priority", "default")

        # Build message from AI response or input
        if ai_response and isinstance(ai_response, dict):
            message = str(ai_response.get("data", ""))
        elif input_data:
            message = json.dumps(input_data, default=str)[:500]
        else:
            message = "Automation completed"

        client = NtfyClient(
            base_url=action.get("ntfy_url", "https://ntfy.sh"),
            default_topic=topic,
        )
        await client.send(message=message, title=title, priority=priority)

    async def _action_create_feed_item(
        self, action: dict[str, Any], input_data: Any, ai_response: Any
    ) -> None:
        """Create a feed item from the automation result."""
        from app.services.feed_service import create_feed_item

        title = action.get("title", "Automation Output")
        source_id = action.get("source_id")
        if not source_id:
            return

        content = ""
        if ai_response and isinstance(ai_response, dict):
            content = str(ai_response.get("data", ""))
        elif input_data:
            content = json.dumps(input_data, default=str)

        async with get_connection() as conn:
            await create_feed_item(conn, {
                "source_id": source_id,
                "project_id": action.get("project_id"),
                "title": title,
                "content": content,
                "item_type": action.get("item_type", "post"),
                "ai_summary": str(ai_response.get("data", ""))[:500] if ai_response else None,
            })

    async def _action_mark_read(
        self, action: dict[str, Any], input_data: Any
    ) -> None:
        """Mark processed feed items as read."""
        from app.services.feed_service import mark_feed_read

        # Extract item IDs from input_data
        item_ids: list[int] = []
        if isinstance(input_data, dict):
            items = input_data.get("items", [])
            item_ids = [item["id"] for item in items if isinstance(item, dict) and "id" in item]

        if item_ids:
            async with get_connection() as conn:
                await mark_feed_read(conn, item_ids=item_ids)

    async def _action_notify_telegram(
        self, action: dict[str, Any], input_data: Any, ai_response: Any
    ) -> None:
        """Send a notification via Telegram bot."""
        import httpx

        bot_token = action.get("bot_token", "")
        chat_id = action.get("chat_id", "")
        if not bot_token or not chat_id:
            raise ValueError("bot_token and chat_id required")

        # Build message
        if ai_response and isinstance(ai_response, dict):
            text = str(ai_response.get("data", ""))
        elif input_data:
            text = json.dumps(input_data, default=str)[:4000]
        else:
            text = "Automation completed"

        # Telegram max 4096 chars
        if len(text) > 4000:
            text = text[:3997] + "..."

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": action.get("parse_mode", "Markdown"),
            "disable_web_page_preview": True,
        }

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                body = resp.json()
                raise RuntimeError(
                    f"Telegram error {resp.status_code}: "
                    f"{body.get('description', resp.text)}"
                )
            logger.info("Telegram notification sent to chat %s", chat_id)

    async def _action_webhook(
        self, action: dict[str, Any], input_data: Any, ai_response: Any
    ) -> dict[str, Any]:
        """POST JSON to a webhook URL."""
        import httpx

        url = action.get("url", "")
        if not url:
            raise ValueError("webhook url required")

        # Build payload
        payload: dict[str, Any] = {
            "event": "automation_result",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if ai_response and isinstance(ai_response, dict):
            payload["report"] = ai_response.get("data")
        if input_data:
            payload["input"] = input_data

        # Optional custom headers
        headers = {"Content-Type": "application/json"}
        for k, v in action.get("headers", {}).items():
            headers[k] = v

        method = action.get("method", "POST").upper()

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.request(method, url, json=payload, headers=headers)
            logger.info("Webhook %s %s → %d", method, url, resp.status_code)
            return {"status_code": resp.status_code}


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_engine: AutomationEngine | None = None


def get_automation_engine() -> AutomationEngine:
    """Get or create the singleton AutomationEngine instance."""
    global _engine
    if _engine is None:
        _engine = AutomationEngine()
    return _engine
